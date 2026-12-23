"""Train a small score-combining layer on validation folds and evaluate on PrivateTest."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as ort
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import softmax
from upgrade import COMPANION, batches, collect_views
from vision import LABELS, ROOT, load_classifier

PLUS = ROOT / "web/models/ferplus/model.onnx"
REORDER = [4,5,6,1,3,2,0,7]
FOCUS = [1,2,5]  # disgust, fear, surprise


def plus_session():
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    return ort.InferenceSession(str(PLUS), options, providers=["CPUExecutionProvider"])


def fer_logits(session, gray):
    return session.run(None, {session.get_inputs()[0].name: gray.reshape(1,1,64,64).astype(np.float32)})[0].reshape(8)[REORDER]


def train_readout(emb, y):
    # Learn the FER2013 label mapping from 1,024 frozen FER+ features.
    # The dataset's original Training split is used exclusively here.
    mean=emb.mean(axis=0)
    scale=np.maximum(0.5,emb.std(axis=0))
    z=((emb-mean)/scale).astype(np.float32)
    target=np.eye(7,dtype=np.float32)[y]
    def objective(params):
        w=params[:-7].reshape(z.shape[1],7).astype(np.float32)
        b=params[-7:].astype(np.float32)
        pred=softmax(z@w+b,axis=1)
        cost= -np.mean(np.log(np.maximum(1e-10,pred[np.arange(len(y)),y])))+0.004*np.sum(w*w)
        diff=(pred-target)/len(y)
        return float(cost),np.r_[((z.T@diff)+.008*w).ravel(),diff.sum(axis=0)].astype(float)
    sol=minimize(objective,np.zeros((z.shape[1]+1)*7),jac=True,method="L-BFGS-B",options={"maxiter":160,"ftol":1e-7})
    weights=sol.x[:-7].reshape(z.shape[1],7)/scale[:,None]
    return weights, sol.x[-7:]-mean@weights


def embeddings(data, split, session, cache):
    stored=cache/(split+"-emb.npz") if cache else None
    if stored and stored.exists():
        with np.load(stored) as d:return d["x"].astype(np.float32),d["y"]
    rows=pq.read_table(next(data.glob(split+'*.parquet'))).to_pylist()
    vectors=[]
    for row in rows:
        gray=cv2.imdecode(np.frombuffer(row["image"]["bytes"],np.uint8),0)
        x=cv2.resize(gray.astype(np.float32),(64,64)).reshape(1,1,64,64)
        vectors.append(session.run(["ReLU670_Output_0"],{session.get_inputs()[0].name:x})[0].reshape(1024))
    vectors=np.array(vectors,dtype=np.float16);labels=np.array([r["label"] for r in rows])
    if stored:np.savez(stored,x=vectors,y=labels)
    return vectors.astype(np.float32),labels


def features(old, raw, adapted):
    def centered(x):
        return x - x.mean(axis=1,keepdims=True)
    return np.column_stack([centered(np.log(np.maximum(1e-7,old))), centered(raw),centered(adapted)])


def fit(x, y, strength):
    mean, scale = x.mean(axis=0), np.maximum(.15, x.std(axis=0))
    z = np.column_stack([(x-mean)/scale, np.ones(len(y))])
    targets = np.eye(7)[y]
    weights = np.ones(7)
    weights[FOCUS] = strength
    weights = weights[y]
    weights /= weights.sum()
    def objective(flat):
        w = flat.reshape(z.shape[1],7)
        p = softmax(z@w,axis=1)
        cost = -(np.log(np.maximum(p,1e-12))*targets*weights[:,None]).sum()+0.002*np.square(w[:-1]).sum()
        grad = z.T@((p-targets)*weights[:,None])
        grad[:-1] += .004*w[:-1]
        return cost, grad.ravel()
    solved = minimize(objective,np.zeros(z.shape[1]*7),jac=True,method="L-BFGS-B",options={"maxiter":400})
    w = solved.x.reshape(z.shape[1],7)
    matrix = w[:-1]/scale[:,None]
    return matrix, w[-1]-mean@matrix


def combine(old, raw, adapted, matrix, bias):
    seven = softmax(features(old,raw,adapted) @ matrix + bias,axis=1)
    contempt = softmax(raw,axis=1)[:,7:8]
    return np.column_stack([seven*(1-contempt),contempt])


def metrics(y, scores):
    mat = np.zeros((7,8),dtype=int)
    np.add.at(mat,(y,scores.argmax(axis=1)),1)
    return dict(correct=int(mat.diagonal().sum()),total=len(y),accuracy=float(mat.diagonal().sum()/len(y)),
                confusion_matrix=mat.tolist(),recall=(mat.diagonal()/mat.sum(axis=1)).tolist())


def extract(folder,split,model,session):
    rows = pq.read_table(next(folder.glob(split+'*.parquet'))).to_pylist()
    y = np.array([r['label'] for r in rows])
    images = np.stack([cv2.imdecode(np.frombuffer(r['image']['bytes'],np.uint8),0) for r in rows])[...,None]
    dataset = batches((images,y))
    old = collect_views(model,dataset,4).mean(axis=0)
    raw = np.stack([fer_logits(session,gray) for x,_ in dataset for gray in (x.numpy()+1)*127.5])
    return old, raw, y


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("--cache",type=Path,help="Optional directory for intermediate predictions")
    args = parser.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
    model,session = load_classifier(COMPANION),plus_session()
    def scores(split):
        cache=args.cache / (split+'-v3-scores.npz') if args.cache else None
        if cache and cache.exists():
            with np.load(cache) as d:return d['old'],d['raw'],d['y']
        old,raw,y=extract(args.data,split,model,session)
        if cache:
            cache.parent.mkdir(exist_ok=True,parents=True)
            np.savez(cache,old=old,raw=raw,y=y)
        return old,raw,y
    emb_train, train_y=embeddings(args.data,'train',session,args.cache)
    head,intercept=train_readout(emb_train,train_y)
    del emb_train
    old,raw,y=scores('publicTest')
    emb,ey=embeddings(args.data,'publicTest',session,args.cache)
    assert np.array_equal(y,ey)
    adapted=emb @ head + intercept
    x=features(old,raw,adapted); folds=np.zeros(len(y),int); rng=np.random.default_rng(73)
    for label in range(7):
        inds=rng.permutation(np.flatnonzero(y==label));folds[inds]=np.arange(len(inds))%5
    prev=metrics(y,old)
    candidates=[]
    from itertools import product
    prev_recall=np.array(prev["recall"])
    for strength in [1,1.4,1.8]:
        pred=np.empty((len(y),8))
        for k in range(5):
            mask=folds==k
            w,b=fit(x[~mask],y[~mask],strength)
            pred[mask]=combine(old[mask],raw[mask],adapted[mask],w,b)
        # Prioritize improvement for each of the three requested labels.
        # Limit the strength of the decision adjustment and the cost to other labels.
        for boosts in product([1.,1.25,1.55,1.9,2.35],repeat=3):
            mult=np.ones(8);mult[FOCUS]=boosts
            m=metrics(y,pred*mult)
            rec=np.array(m["recall"]); delta=rec-prev_recall
            matrix=np.array(m["confusion_matrix"])
            precision=matrix.diagonal()/np.maximum(1,matrix.sum(axis=0)[:7])
            if (m["accuracy"]>=prev["accuracy"]-.021 and min(delta[[0,3,4,6]])>=-.12
                and np.all(precision[FOCUS]>[.32,.35,.58])):
                key=(min(delta[FOCUS]),np.mean(delta[FOCUS]),m["accuracy"])
                candidates.append((key,strength,mult,m))
    if not candidates:
        raise RuntimeError("No configuration meets the validation constraints")
    _,strength,mult,valid=max(candidates,key=lambda c:c[0])
    print('validation choice',strength,valid['recall'],flush=True)
    w,b=fit(x,y,strength)
    old,raw,y=scores('privateTest')
    emb,ey=embeddings(args.data,'privateTest',session,args.cache)
    assert np.array_equal(y,ey)
    adapted=emb @ head + intercept
    before,after=metrics(y,old),metrics(y,combine(old,raw,adapted,w,b)*mult)
    report=dict(labels=list(LABELS)+['Contempt'],focus=FOCUS,validation_count=prev['total'],validation_folds=5,
                readout=head.tolist(),readout_bias=intercept.tolist(),training_rows=len(train_y),loss_weight=strength,decision_weights=mult.tolist(),matrix=w.tolist(),bias=b.tolist(),validation_before=prev,validation_selected=valid,
                test_before=before,test_after=after,crop_scale=1.12)
    destination=ROOT/'web/models/studio.json'
    if destination.exists():
        shipped=json.loads(destination.read_text())
        report['crop_scale']=shipped.get('crop_scale',1.12)
        if 'frame_test' in shipped and shipped.get('test_after')==after:
            report['frame_test']=shipped['frame_test']
    destination.write_text(json.dumps(report,indent=2)+'\n')
    print('test before and after',before['recall'],after['recall'],before['accuracy'],after['accuracy'],flush=True)

if __name__=="__main__":
    main()

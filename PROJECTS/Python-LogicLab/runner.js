/* Python code runs in a dedicated browser worker, separate from the interface. */
let enginePromise;
async function engine(){
 if(!enginePromise)enginePromise=(async()=>{
   importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');
   const py=await loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'});
   postMessage({type:'ready'});return py;
 })();
 return enginePromise;
}
self.onmessage=async e=>{
 const d=e.data;if(d.type!=='run')return;
 try{
  const py=await engine();
  py.globals.set('USER_CODE_JS',d.code);
  py.globals.set('TESTS_JSON_JS',JSON.stringify(d.tests));
  const value=await py.runPythonAsync(`
import json, traceback, copy
_code = USER_CODE_JS
_tests = json.loads(TESTS_JSON_JS)
_results = []
try:
    _namespace = {}
    exec(_code, _namespace)
    _fn = _namespace.get('solve')
    if not callable(_fn):
        raise ValueError('Define a function named solve(...) as shown in the starter code.')
    for _t in _tests:
        try:
            _args = copy.deepcopy(_t['args'])
            _actual = _fn(*_args)
            _ok = _actual == _t['expected']
            _results.append({'ok': bool(_ok), 'actual': repr(_actual)[:400], 'error': None})
        except Exception as _ex:
            _results.append({'ok': False, 'actual': 'Error', 'error': ''.join(traceback.format_exception_only(type(_ex), _ex)).strip()[:500]})
except Exception as _ex:
    _results = [{'ok': False, 'actual': 'Could not execute function', 'error': ''.join(traceback.format_exception_only(type(_ex), _ex)).strip()[:500]} for _ in _tests]
json.dumps(_results)
`);
  postMessage({type:'result',runId:d.runId,results:JSON.parse(value)});
 }catch(err){enginePromise=null;postMessage({type:'error',runId:d.runId,message:String(err?.message||err)})}
};

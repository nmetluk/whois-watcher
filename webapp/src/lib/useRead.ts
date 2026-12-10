import { failure, type Failure } from './api-error';
import {useCallback,useEffect,useRef,useState} from 'react';
/** Each matching request owns data/error/loading; unmount/retry invalidates older replies. */
export function useRead<T>(fetcher:()=>Promise<T>) {
 const [data,setData]=useState<T|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState<Failure>(false);
 const generation=useRef(0);
 const load=useCallback(async()=>{const id=++generation.current;setLoading(true);setError(false);try{const value=await fetcher();if(id===generation.current)setData(value);}catch(e){if(id===generation.current){setError(failure(e));setData(null);}}finally{if(id===generation.current)setLoading(false);}},[fetcher]);
 useEffect(()=>{void load();return()=>{generation.current++;};},[load]);
 return {data,loading,error,retry:load};
}

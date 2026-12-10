import { failure, type Failure } from './api-error';
import { useCallback, useEffect, useEffectEvent, useState } from 'react';
/** Only the current fetcher/retry may publish. Cleanup also fences StrictMode/unmount. */
export function useRead<T>(fetcher: () => Promise<T>, onSuccess?: (value: T) => void, onError?: (reason: unknown) => void) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{
    fetcher: typeof fetcher; revision: number; data: T | null; error: Failure;
  } | null>(null);
  const received = useEffectEvent((value: T) => onSuccess?.(value));
  const rejected = useEffectEvent((reason: unknown) => onError?.(reason));
  useEffect(() => {
    let active = true;
    fetcher().then(
      data => { if (active) { setResult({ fetcher, revision, data, error: false }); received(data); } },
      reason => { if (active) { setResult({ fetcher, revision, data: null, error: failure(reason) }); rejected(reason); } },
    );
    return () => { active = false; };
  }, [fetcher, revision]);
  const retry = useCallback(() => setRevision(value => value + 1), []);
  const matching = result?.fetcher === fetcher && result.revision === revision;
  return { data: matching ? result.data : null, loading: !matching,
    error: matching ? result.error : false, retry };
}

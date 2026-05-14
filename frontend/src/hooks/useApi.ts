import { useState, useEffect, useCallback, useRef } from "react";

interface UseQueryResult<T> {
  data: T | null;
  loading: boolean;
  error: Error | null;
  refresh: () => void;
}

export function useQuery<T>(fetcher: () => Promise<T>, deps: unknown[] = []): UseQueryResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const mounted = useRef(true);

  const fetch = useCallback(() => {
    setLoading(true);
    setError(null);
    fetcher()
      .then((result) => {
        if (mounted.current) setData(result);
      })
      .catch((err) => {
        if (mounted.current) setError(err instanceof Error ? err : new Error(String(err)));
      })
      .finally(() => {
        if (mounted.current) setLoading(false);
      });
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    mounted.current = true;
    fetch();
    return () => {
      mounted.current = false;
    };
  }, [fetch]);

  return { data, loading, error, refresh: fetch };
}

interface UseMutationResult<T, Args extends unknown[] = unknown[]> {
  execute: (...args: Args) => Promise<T>;
  loading: boolean;
  error: Error | null;
}

export function useMutation<T, Args extends unknown[] = unknown[]>(
  mutator: (...args: Args) => Promise<T>
): UseMutationResult<T, Args> {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const execute = useCallback(
    async (...args: Args) => {
      setLoading(true);
      setError(null);
      try {
        const result = await mutator(...args);
        return result;
      } catch (err) {
        const e = err instanceof Error ? err : new Error(String(err));
        setError(e);
        throw e;
      } finally {
        setLoading(false);
      }
    },
    [mutator]
  );

  return { execute, loading, error };
}

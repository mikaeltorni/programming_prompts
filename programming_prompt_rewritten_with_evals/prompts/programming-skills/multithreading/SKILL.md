---
name: multithreading
description: >-
  v0.0.1 - Run independent slow work concurrently: when a loop waits on
  subprocesses, files or network once per item, use a bounded pool, show each
  result as it finishes, and keep shared state on one thread.
---
# Multithreading

Before writing or changing a loop, check what each item waits for. When items
are independent and each one waits on a subprocess, Git, disk, network or
database call, load them concurrently in the first draft. Typical cases: a scan
over worktrees or repositories, a list that fills row by row, several API calls.

Keep the plain loop when an item needs the previous result, order of side
effects matters, there are only one or two quick items, or the target must be
accessed one at a time (one Git index, one database writer, a rate limit).

## Choose the tool

- Waiting on I/O or subprocesses: threads, such as `ThreadPoolExecutor`.
- Heavy pure-Python calculation: processes; threads do not speed it up under
  the standard interpreter lock.
- Code that is already async: its own tasks with a semaphore.
- One command that accepts many items: one batched call beats many threads.

Reuse the project's existing pool or helper before adding another.

## Rules

1. **Bound the pool.** Use a named limit, normally 4-8 for subprocess work, and
   never more workers than items. Do not start one thread per item without a
   limit, or nest a pool inside another pool's workers.
2. **Keep workers independent.** A worker takes its input and returns a result.
   Update shared state, UI and files on the one thread that collects results.
   Check that everything the worker calls is safe to run in parallel, including
   caches, clients and connections.
3. **Never hold a lock while waiting.** Do not hold a lock during slow work or
   while collecting a result; a worker needing that lock would deadlock.
4. **Show progress early.** Use `as_completed` when users watch results arrive.
   Use `map` when output order matters. Store results by key, not arrival order.
5. **Isolate failures.** Handle each item's error with its item name. One failure
   must not discard the other results or disappear silently.
6. **Stop cleanly.** Give slow calls a timeout. When results are no longer
   wanted, cancel queued work and ignore late results. Always shut the pool down.
7. **Keep the interface responsive.** Never wait for the pool on a UI, input or
   event-loop thread.

```python
from concurrent.futures import ThreadPoolExecutor, as_completed

MAX_LOADERS = 8


def load_all(paths, load):
    """Yield each loaded path as soon as it finishes.
    Parameters: paths - independent inputs; load - thread-safe loader.
    Returns: an iterator of path, result and error.
    """
    print(f"paths={paths} load={load}")
    if paths:
        pool = ThreadPoolExecutor(max_workers=min(MAX_LOADERS, len(paths)))
        try:
            jobs = {pool.submit(load, path): path for path in paths}
            for job in as_completed(jobs):
                error = job.exception()
                yield jobs[job], None if error else job.result(), error
        finally:
            pool.shutdown(cancel_futures=True)
    print(None)
```

## Check

When tests are allowed, prove overlap with a barrier or event that only
simultaneous workers can pass, not with sleeps or timing limits. Cover one
failing item and early cancellation. When reporting a speedup, measure the old
and new versions on the same input.

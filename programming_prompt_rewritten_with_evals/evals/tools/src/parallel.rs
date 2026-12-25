//! Running independent slow work several items at a time.

use crate::trace;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Mutex, PoisonError};

/// Most items to work on at once.
const MAX_WORKERS: usize = 8;

/// Apply a function to every item, several at a time.
///
/// Parameters: items - independent inputs; work - thread-safe function.
///
/// Returns: one result per item, in item order.
pub fn map<T: Sync, R: Send>(items: &[T], work: impl Fn(&T) -> R + Sync) -> Vec<R> {
    trace!("parallel::map items={}", items.len());
    let next = AtomicUsize::new(0);
    let results = Mutex::new(Vec::with_capacity(items.len()));
    std::thread::scope(|scope| {
        for _ in 0..items.len().min(MAX_WORKERS) {
            scope.spawn(|| {
                loop {
                    let index = next.fetch_add(1, Ordering::Relaxed);
                    let Some(item) = items.get(index) else { break };
                    let result = work(item);
                    results.lock().unwrap_or_else(PoisonError::into_inner).push((index, result));
                }
            });
        }
    });
    let mut results = results.into_inner().unwrap_or_else(PoisonError::into_inner);
    results.sort_by_key(|(index, _)| *index);
    trace!("parallel::map results={}", results.len());
    results.into_iter().map(|(_, result)| result).collect()
}

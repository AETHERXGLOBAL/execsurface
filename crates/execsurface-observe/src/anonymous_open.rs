//! Internal, in-memory diagnostics for successful opens with O_TMPFILE entry flags.
//!
//! A snapshot describes one syscall-exit stop. A shared descriptor table may
//! change between that stop and the procfs read. Device and inode numbers can
//! be reused and a file may later acquire a name. Never join these samples to
//! later I/O or compare them across runs as authoritative object identities.

pub use super::linux_ptrace::KernelFileMetadata;
use super::{linux_ptrace, lock_session, BackendObservation, CommandSpec, ObserveError};
use super::{ObserveOptions, PTRACE_BACKEND};

pub const SNAPSHOT_LIMIT: usize = 256;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Snapshot {
    /// The entry event in the raw observation returned alongside this sidecar.
    pub entry_sequence: u64,
    pub tid: i32,
    pub fd: i32,
    pub flags: u64,
    /// Absent when the fd path or metadata could not be read.
    pub object: Option<KernelFileMetadata>,
}

impl Snapshot {
    pub fn sampled_unlinked_regular_file(&self) -> bool {
        self.object
            .is_some_and(|m| m.file_type == libc::S_IFREG && m.nlink == 0)
    }
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Snapshots {
    pub samples: Vec<Snapshot>,
    /// Successful opens omitted by the raw event budget or snapshot cap.
    pub omitted: usize,
}

impl Snapshots {
    pub(super) fn record(
        &mut self,
        entry_sequence: Option<u64>,
        tid: i32,
        fd: i32,
        flags: u64,
        object: Option<KernelFileMetadata>,
    ) {
        let room = self.samples.len() < SNAPSHOT_LIMIT;
        if let Some(entry_sequence) = entry_sequence.filter(|_| room) {
            self.samples.push(Snapshot {
                entry_sequence,
                tid,
                fd,
                flags,
                object,
            });
        } else {
            self.omitted = self.omitted.saturating_add(1);
        }
    }
}

/// Run once, using the same serialization and completeness guards as the
/// default observer. The sidecar has no effect on raw v2 or verdicts.
pub fn observe(
    spec: &CommandSpec,
    options: ObserveOptions,
) -> Result<(BackendObservation, Snapshots), ObserveError> {
    let _session_guard = lock_session()?;
    let mut ptrace = linux_ptrace::observe(spec, options)?;
    let snapshots = std::mem::take(&mut ptrace.anonymous_opens);
    Ok((PTRACE_BACKEND.finalize(ptrace)?, snapshots))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn snapshots_bound_storage_and_preserve_missing_or_conflicting_metadata() {
        let mut snapshots = Snapshots::default();
        for sequence in 1..=SNAPSHOT_LIMIT + 1 {
            let object = (sequence != 1).then_some(KernelFileMetadata {
                dev: 1,
                ino: 2,
                file_type: if sequence == 2 {
                    libc::S_IFDIR
                } else {
                    libc::S_IFREG
                },
                nlink: u64::from(sequence == 3),
            });
            let flags = (libc::O_TMPFILE | libc::O_RDWR) as u64;
            snapshots.record(Some(sequence as u64), 1, 3, flags, object);
        }
        assert_eq!(snapshots.samples.len(), SNAPSHOT_LIMIT);
        assert_eq!(snapshots.omitted, 1);
        assert!(snapshots.samples[0].object.is_none());
        assert!(!snapshots.samples[0].sampled_unlinked_regular_file());
        assert!(!snapshots.samples[1].sampled_unlinked_regular_file());
        assert!(!snapshots.samples[2].sampled_unlinked_regular_file());
        assert!(snapshots.samples[3].sampled_unlinked_regular_file());
    }
}

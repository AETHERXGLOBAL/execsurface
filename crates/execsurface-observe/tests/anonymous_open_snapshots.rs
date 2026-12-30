#![cfg(all(target_os = "linux", target_arch = "x86_64"))]
#![cfg(feature = "m8-parity-internal")]

use std::fs;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

use execsurface_model::{FileOperation, Observation, RawEventKind};
use execsurface_observe::anonymous_open::{observe, Snapshot};
use execsurface_observe::{CollectionCompleteness, CommandSpec, ObserveOptions};

fn directory(label: &str) -> PathBuf {
    let pid = std::process::id();
    let root = std::env::temp_dir()
        .canonicalize()
        .expect("resolve temporary root")
        .join(format!("execsurface-snapshots-{label}-{pid}"));
    fs::create_dir(&root).expect("create fresh directory");
    root
}

fn fixture(mode: &str, target: &Path) -> CommandSpec {
    CommandSpec::new(env!("CARGO_BIN_EXE_execsurface-fixture"))
        .arg(mode)
        .arg(target.as_os_str())
}

#[test]
fn two_live_anonymous_opens_match_independent_fstat_and_remain_incomplete() {
    let root = directory("pair");
    let output = root.join("fstat");
    let spec = fixture("anonymous-pair", &root).arg(output.as_os_str());
    let (result, snapshots) = observe(&spec, ObserveOptions::default()).expect("observe pair");
    let raw = &result.observation;
    assert_eq!(raw.outcome.exit_code, Some(0), "O_TMPFILE must succeed");
    let report = fs::read_to_string(&output).expect("read independent fstat results");
    fs::remove_file(output).expect("remove fixture report");
    fs::remove_dir(&root).expect("anonymous files must leave no names");

    assert!(!raw.complete);
    assert_eq!(
        result.completeness,
        CollectionCompleteness::IncompleteCapability
    );
    assert!(!result.completeness.pass_eligible());
    assert_eq!(snapshots.omitted, 0);
    assert_eq!(snapshots.samples.len(), 2);
    assert_eq!(report.lines().count(), 2);
    let first = &snapshots.samples[0];
    let second = &snapshots.samples[1];
    assert!(first.entry_sequence < second.entry_sequence);
    assert_ne!(first.fd, second.fd);
    assert_ne!(first.object, second.object);

    for (sample, line) in snapshots.samples.iter().zip(report.lines()) {
        assert!(sample.sampled_unlinked_regular_file());
        let object = sample.object.expect("metadata at open exit");
        let expected = format!(
            "{} {} {} {} {}",
            sample.fd, object.dev, object.ino, object.file_type, object.nlink
        );
        assert_eq!(line, expected);
        let entry = raw
            .events
            .iter()
            .find(|event| event.sequence == sample.entry_sequence)
            .expect("retained entry event");
        assert_eq!(entry.tid, sample.tid);
        assert!(matches!(
            &entry.kind,
            RawEventKind::FilePathAccess {
                operation: FileOperation::Open,
                path,
                flags: Some(flags),
            } if Path::new(path) == root && *flags == sample.flags
        ));
        let mask = (libc::O_TMPFILE | libc::O_RDWR) as u64;
        assert_eq!(sample.flags & mask, mask);
    }
}

#[test]
fn dropped_open_cannot_borrow_the_last_retained_sequence() {
    let root = directory("budget");
    let spec = fixture("anonymous-open", &root);
    let options = ObserveOptions { event_limit: 1 };
    let (result, snapshots) = observe(&spec, options).expect("observe limited fixture");
    fs::remove_dir(root).expect("remove test directory");
    let raw = &result.observation;
    assert_eq!(raw.outcome.exit_code, Some(0), "O_TMPFILE must succeed");
    assert_eq!(raw.events.len(), 1);
    assert!(!raw.complete);
    assert_eq!(result.completeness, CollectionCompleteness::IncompleteLimit);
    assert!(snapshots.samples.is_empty());
    assert_eq!(snapshots.omitted, 1);
}

#[test]
fn failed_open_and_directory_open_produce_no_success_samples() {
    let root = directory("controls");
    let missing = fixture("anonymous-open-missing", &root.join("absent"));
    for spec in [missing, fixture("directory-open", &root)] {
        let (result, snapshots) = observe(&spec, ObserveOptions::default()).expect("observe");
        assert_eq!(result.observation.outcome.exit_code, Some(0));
        assert!(result.observation.complete);
        assert!(snapshots.samples.is_empty());
        assert_eq!(snapshots.omitted, 0);
    }
    fs::remove_dir(root).expect("remove test directory");
}

fn observe_lifetime(mode: &str, root: &Path, target: &Path) -> (Observation, Snapshot) {
    let spec = fixture(mode, root).arg(target.as_os_str());
    let (result, snapshots) = observe(&spec, ObserveOptions::default()).expect("observe lifetime");
    let raw = result.observation;
    assert_eq!(raw.outcome.exit_code, Some(0), "{mode} must succeed");
    assert_eq!(raw.schema_version, 2);
    assert!(!raw.complete);
    assert!(!result.completeness.pass_eligible());
    assert!(raw
        .warnings
        .iter()
        .any(|w| w.code == "otmpfile_identity_unrepresentable"));
    assert_eq!(snapshots.omitted, 0);
    assert_eq!(snapshots.samples.len(), 1);
    let sample = snapshots.samples[0];
    assert!(sample.sampled_unlinked_regular_file());
    let mask = (libc::O_TMPFILE | libc::O_RDWR) as u64;
    assert_eq!(sample.flags & mask, mask);
    let entry = raw
        .events
        .iter()
        .find(|event| event.sequence == sample.entry_sequence)
        .expect("sample must refer to the original open");
    assert_eq!(sample.tid, entry.tid);
    assert!(matches!(
        &entry.kind,
        RawEventKind::FilePathAccess {
            operation: FileOperation::Open,
            flags: Some(flags),
            path,
        } if Path::new(path) == root && *flags == sample.flags
    ));
    (raw, sample)
}

fn writes(raw: &Observation) -> Vec<(i32, &Path)> {
    raw.events
        .iter()
        .filter_map(|event| match &event.kind {
            RawEventKind::FileDescriptorAccess {
                operation: FileOperation::Write,
                fd,
                path,
            } => Some((*fd, Path::new(path))),
            _ => None,
        })
        .collect()
}

#[test]
fn duplicate_keeps_original_after_close_and_named_descriptor_reuse() {
    let root = directory("reuse");
    // Distinct parents keep the two paths distinguishable even on inode 123.
    let other = root.join("named");
    fs::create_dir(&other).expect("create replacement directory");
    let named = other.join("#123 (deleted)");
    let (raw, sample) = observe_lifetime("anonymous-reuse", &root, &named);
    let stat = fs::metadata(&named).expect("replacement exists");
    assert_eq!(fs::read(&named).expect("read replacement"), b"n");
    fs::remove_file(&named).expect("remove replacement");
    fs::remove_dir(other).expect("remove replacement directory");
    fs::remove_dir(&root).expect("no other names");

    let original = sample.object.expect("sample from original");
    assert_ne!((original.dev, original.ino), (stat.dev(), stat.ino()));
    let events = writes(&raw);
    assert_eq!(events.len(), 3);
    assert_eq!(events[0].0, sample.fd);
    assert_eq!(events[0].1.parent(), Some(root.as_path()));
    assert_eq!(events[1], (sample.fd, named.as_path()));
    assert_ne!(events[2].0, sample.fd);
    assert_eq!(events[2].1, events[0].1);
}

#[test]
fn successful_link_preserves_zero_link_snapshot_and_reports_transition() {
    let root = directory("linked");
    let target = root.join("published");
    let (raw, sample) = observe_lifetime("anonymous-link", &root, &target);
    let stat = fs::metadata(&target).expect("linked file exists");
    assert_eq!(fs::read(&target).expect("read linked file"), b"ab");
    fs::remove_file(target).expect("remove linked file");
    fs::remove_dir(root).expect("remove directory");

    let original = sample.object.expect("sample before linkat");
    assert_eq!((original.dev, original.ino), (stat.dev(), stat.ino()));
    assert_eq!(original.nlink, 0);
    assert_eq!(stat.nlink(), 1);
    assert!(raw
        .warnings
        .iter()
        .any(|w| w.code == "hardlink_namespace_transition_unmodeled"));
    let events = writes(&raw);
    assert_eq!(events.len(), 2);
    assert!(events.iter().all(|(fd, _)| *fd == sample.fd));
}

#[test]
fn failed_link_keeps_destination_and_does_not_report_a_transition() {
    let root = directory("exists");
    let target = root.join("existing");
    fs::write(&target, b"prior").expect("seed destination");
    let (raw, sample) = observe_lifetime("anonymous-link-existing", &root, &target);
    assert_eq!(fs::read(&target).expect("read destination"), b"prior");
    fs::remove_file(&target).expect("remove destination");
    fs::remove_dir(root).expect("remove directory");
    assert!(!raw
        .warnings
        .iter()
        .any(|w| w.code == "hardlink_namespace_transition_unmodeled"));
    let events = writes(&raw);
    assert_eq!(events.len(), 2);
    for (fd, path) in events {
        assert_eq!(fd, sample.fd);
        assert_ne!(path, target.as_path());
    }
}

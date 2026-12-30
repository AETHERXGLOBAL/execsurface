#![cfg(all(target_os = "linux", target_arch = "x86_64"))]
#![cfg(feature = "m8-parity-internal")]

use std::fs;
use std::path::{Path, PathBuf};

use execsurface_model::{FileOperation, RawEventKind};
use execsurface_observe::anonymous_open::observe;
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

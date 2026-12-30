#![cfg(all(target_os = "linux", target_arch = "x86_64"))]

use std::fs;
use std::path::{Path, PathBuf};
use std::process;

use execsurface_model::{FileOperation, RawEventKind};
use execsurface_observe::{
    observe_command_with_backend, BackendObservation, CollectionCompleteness, CommandSpec,
};

const ANONYMOUS: &str = "otmpfile_identity_unrepresentable";
const DIVERGENCE: &str = "side_effectful_open_identity_divergence";

fn workspace(label: &str) -> PathBuf {
    let root = std::env::temp_dir()
        .canonicalize()
        .expect("resolve temporary directory")
        .join(format!("execsurface-{label}-{}", process::id()));
    fs::create_dir(&root).expect("create fresh test directory");
    root
}

fn trace(mode: &str, target: &Path, required_flags: i32) -> BackendObservation {
    let spec = CommandSpec::new(env!("CARGO_BIN_EXE_execsurface-fixture"))
        .arg(mode)
        .arg(target.as_os_str());
    let result = observe_command_with_backend(&spec).expect("observe real fixture");
    let raw = &result.observation;
    assert_eq!(
        raw.outcome.exit_code,
        Some(0),
        "{mode} must succeed, including filesystem support for the requested flags"
    );
    assert!(raw.events.iter().any(|event| matches!(
        &event.kind,
        RawEventKind::FilePathAccess {
            operation: FileOperation::Open,
            path,
            flags: Some(flags),
        } if Path::new(path) == target && *flags as i32 & required_flags == required_flags
    )));
    result
}

fn assert_complete(result: &BackendObservation) {
    let raw = &result.observation;
    assert!(raw.complete, "{:?}", raw.warnings);
    assert_eq!(result.completeness, CollectionCompleteness::Complete);
    assert!(!raw
        .warnings
        .iter()
        .any(|warning| warning.code == ANONYMOUS || warning.code == DIVERGENCE));
}

#[test]
fn successful_anonymous_open_retains_the_write_but_cannot_authorize_a_surface() {
    let dir = workspace("anonymous");
    let result = trace("anonymous-open", &dir, libc::O_TMPFILE | libc::O_RDWR);
    fs::remove_dir(&dir).expect("anonymous open must leave no directory entry");

    let raw = &result.observation;
    assert_eq!(raw.schema_version, 2);
    assert!(!raw.complete);
    assert_eq!(
        result.completeness,
        CollectionCompleteness::IncompleteCapability
    );
    assert!(!result.completeness.pass_eligible());
    for code in [ANONYMOUS, DIVERGENCE] {
        assert!(raw.warnings.iter().any(|warning| warning.code == code));
    }
    // The write must retain a kernel object path beneath the lexical directory.
    assert!(raw.events.iter().any(|event| matches!(
        &event.kind,
        RawEventKind::FileDescriptorAccess {
            operation: FileOperation::Write,
            path,
            ..
        } if Path::new(path).parent() == Some(dir.as_path())
    )));
}

#[test]
fn failed_anonymous_attempt_retains_intent_without_a_success_warning() {
    let dir = workspace("missing");
    let missing = dir.join("absent");
    let result = trace("anonymous-open-missing", &missing, libc::O_TMPFILE);
    fs::remove_dir(&dir).expect("missing path must remain absent");
    assert_complete(&result);
}

#[test]
fn directory_flag_alone_does_not_imply_an_anonymous_file() {
    let dir = workspace("directory");
    let result = trace("directory-open", &dir, libc::O_DIRECTORY);
    fs::remove_dir(&dir).expect("remove empty test directory");
    assert_complete(&result);
}

#[test]
fn named_create_stays_complete_even_when_its_name_looks_anonymous() {
    let dir = workspace("named");
    let path = dir.join("#123 (deleted)");
    let result = trace("ordinary-create", &path, libc::O_CREAT | libc::O_EXCL);
    assert_eq!(fs::read(&path).expect("read named file"), b"x");
    fs::remove_file(&path).expect("remove named file");
    fs::remove_dir(&dir).expect("remove test directory");
    assert_complete(&result);
}

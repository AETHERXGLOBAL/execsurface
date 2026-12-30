#![cfg(all(target_os = "linux", target_arch = "x86_64"))]

use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

fn root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn read(path: &str) -> String {
    fs::read_to_string(root().join(path)).unwrap_or_else(|error| {
        panic!("cannot read {path}: {error}");
    })
}

fn temp_dir(name: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("clock")
        .as_nanos();
    let path = std::env::temp_dir().join(format!(
        "execsurface-v1-rc1-round-b-{name}-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&path).expect("create temp dir");
    path
}

fn release_contract(args: &[&str]) -> Output {
    Command::new("python3")
        .arg(root().join(".github/scripts/release_contract.py"))
        .args(args)
        .current_dir(root())
        .output()
        .expect("run release contract")
}

#[test]
fn release_classifier_rejects_mismatched_and_prerelease_v1_identities() {
    let mismatched = release_contract(&["classify", "--version", "1.0.0", "--tag", "v1.0.1"]);
    assert_eq!(mismatched.status.code(), Some(2));

    let prerelease = release_contract(&[
        "classify",
        "--version",
        "1.0.0-rc.1",
        "--tag",
        "v1.0.0-rc.1",
    ]);
    assert_eq!(prerelease.status.code(), Some(2));

    let stable = release_contract(&["classify", "--version", "1.0.0", "--tag", "v1.0.0"]);
    assert!(stable.status.success());
    let stdout = String::from_utf8_lossy(&stable.stdout);
    assert!(stdout.contains(r#""stable_channel": "v1""#));
    assert!(stdout.contains(r#""is_prerelease": false"#));
}

#[test]
fn release_request_validation_rejects_wrong_channel_and_stale_action_tag() {
    let dir = temp_dir("release-request");
    let request = dir.join("request.json");

    fs::write(
        &request,
        r#"{
  "version": "1.0.0",
  "tag": "v1.0.0",
  "stable_channel": "v0.1",
  "request_revision": 1
}
"#,
    )
    .expect("write wrong-channel request");

    let request_arg = request.to_string_lossy().into_owned();
    let wrong_channel = release_contract(&[
        "validate-request",
        "--request",
        &request_arg,
        "--package-version",
        "1.0.0",
        "--release-tag-file",
        "v1.0.0",
    ]);
    assert_eq!(wrong_channel.status.code(), Some(2));

    fs::write(
        &request,
        r#"{
  "version": "1.0.0",
  "tag": "v1.0.0",
  "stable_channel": "v1",
  "request_revision": 1
}
"#,
    )
    .expect("write stable request");

    let stale_tag = release_contract(&[
        "validate-request",
        "--request",
        &request_arg,
        "--package-version",
        "1.0.0",
        "--release-tag-file",
        "v0.1.0-alpha.6",
    ]);
    assert_eq!(stale_tag.status.code(), Some(2));

    let previous_pin = release_contract(&[
        "validate-request",
        "--request",
        ".release/release-request.json",
        "--package-version",
        "1.0.1",
        "--release-tag-file",
        "v1.0.0",
    ]);
    assert_eq!(previous_pin.status.code(), Some(2));

    let _ = fs::remove_dir_all(dir);
}

#[test]
fn patch_request_requires_exact_authorization_and_bounded_public_claims() {
    let request = read(".release/release-request.json");
    let readme = read("README.md");
    let status = read("docs/STATUS.md");
    let decision = read("docs/release/V1_0_0_RELEASE_DECISION.md");
    let notes = read("docs/releases/v1.0.0.md");

    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&request).expect("release request"),
        serde_json::json!({
            "version": "1.0.1",
            "tag": "v1.0.1",
            "stable_channel": "v1",
            "request_revision": 3
        })
    );
    let patch_decision = read("docs/release/V1_0_1_RELEASE_DECISION.md");
    let patch = read("docs/releases/v1.0.1.md");
    assert!(patch_decision.contains("RELEASE_V1_0_1_AUTHORIZED_BOUNDED"));
    let pending = patch.contains("PUBLICATION PENDING");
    let published = patch.contains("PUBLISHED STABLE RELEASE — INTERNALLY QUALIFIED BOUNDED");
    assert_ne!(pending, published, "ambiguous patch release state");
    assert!(patch.contains("Independent external validation is not claimed"));
    assert!(
        decision.contains("RELEASE_V1_0_AUTHORIZED_BOUNDED"),
        "published stable state requires explicit bounded release authorization"
    );
    assert!(
        notes.contains("PUBLISHED STABLE RELEASE — INTERNALLY QUALIFIED BOUNDED"),
        "release record must prove publication rather than remain in a pending state"
    );

    let public = if pending { "v1.0.0" } else { "v1.0.1" };
    assert!(readme.contains(&format!("Current stable release:** **{public}**")));
    assert!(status.contains(&format!("Public release: `{public}`")));
    for doc in [&readme, &status, &patch] {
        for forbidden in [
            "independently validated",
            "externally certified",
            "proven in production",
            "industry validated",
            "universally production-ready",
        ] {
            assert!(
                !doc.to_ascii_lowercase().contains(forbidden),
                "current public document makes forbidden maturity claim: {forbidden}"
            );
        }
    }

    assert!(
        status.contains("Previous public Alpha `v0.1.0-alpha.6` remains immutable"),
        "published state must retain Alpha.6 as immutable historical/rollback evidence"
    );
}
#[test]
fn release_workflows_enforce_governance_and_consumer_ordering() {
    let promote = read(".github/workflows/promote-release.yml");
    let release = read(".github/workflows/release.yml");

    let governance = promote
        .find("- name: Verify immutable stable-v1 tag governance")
        .expect("stable-v1 governance guard");
    let tag_creation = promote
        .find("- name: Create immutable version tag")
        .expect("immutable tag creation");
    assert!(
        governance < tag_creation,
        "stable-v1 tag governance must execute before immutable tag creation"
    );

    let immutable = release
        .find("\n  immutable-action-consumer:\n")
        .expect("immutable Action consumer");
    let publish = release
        .find("\n  publish-crates:\n")
        .expect("registry publication");
    let promote_stable = release
        .find("\n  promote-stable:\n")
        .expect("stable channel promotion");
    let stable = release
        .find("\n  stable-action-consumer:\n")
        .expect("stable Action consumer");
    let alpha = release
        .find("\n  publish-alpha-crates:\n")
        .expect("Alpha registry publication");

    assert!(
        immutable < publish && publish < promote_stable && promote_stable < stable,
        "immutable proofs, registry install, channel promotion and stable proof must run in order"
    );
    assert!(stable < alpha, "Alpha publication must follow Action proof");
    let immutable_job = &release[immutable..publish];
    let registry_job = &release[publish..promote_stable];
    let proofs = "release, binary-consumer, cargo-tag-consumer, immutable-action-consumer";
    let promotion_job = &release[promote_stable..stable];
    let stable_job = &release[stable..alpha];
    let alpha_job = &release[alpha..];
    let reusable = "uses: ./.github/workflows/publish-crates.yml";
    for job in [immutable_job, stable_job] {
        for verdict in ["pass", "review", "block", "error"] {
            assert!(job.contains(&format!("id: {verdict}\n")));
            let name = verdict.to_ascii_uppercase();
            assert!(job.contains(&format!("test \"${name}_VERDICT\" = \"{verdict}\"")));
        }
    }
    assert!(registry_job.contains(&format!("needs: [{proofs}]")));
    assert!(registry_job.contains("needs.release.outputs.is-prerelease == 'false'"));
    assert!(registry_job.contains(reusable));
    assert!(promotion_job.contains(&format!("needs: [{proofs}, publish-crates]")));
    assert!(promotion_job.contains("needs.publish-crates.result == 'success'"));
    assert!(promotion_job.contains("needs.publish-crates.result == 'skipped'"));
    assert!(stable_job.contains("needs: [release, promote-stable]"));
    assert!(alpha_job.contains("needs: [release, stable-action-consumer]"));
    assert!(alpha_job.contains("needs.release.outputs.is-prerelease == 'true'"));
    assert!(alpha_job.contains("needs.stable-action-consumer.result == 'success'"));
    assert!(alpha_job.contains(reusable));
    assert!(!release.contains("gh workflow run publish-crates.yml"));

    let registry = read(".github/workflows/publish-crates.yml");
    assert!(registry.contains("workflow_call:"));
    assert!(!registry.contains("workflow_dispatch:"));
}

#[test]
fn environment_floor_negative_evidence_remains_in_stable_contract() {
    let compatibility = read("docs/COMPATIBILITY.md");
    assert!(compatibility.contains("PASS on Ubuntu 24.04 x86_64"));
    assert!(compatibility.contains("FAIL on Ubuntu 22.04"));
    assert!(compatibility.contains("GLIBC_2.39"));
    assert!(compatibility.contains("exact-version local build/install"));
}

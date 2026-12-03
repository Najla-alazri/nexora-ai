# Release candidate checklist — approval required
- [x] Architecture, case study, demo guide and portfolio drafts prepared.
- [x] Default public synthetic-only mode; no secrets required.
- [ ] Verify commit diff, final CI, demo repeatability, Chromium workflow and dependency review in PR.
- [ ] Owner review of code, limitations, attribution and portfolio copy.
- [ ] Owner explicitly approves PR merge and release publication.
- [ ] Verify merged main CI before tagging a release (suggest v1.0.0-research, not yet created).
- [ ] Confirm free hosting eligibility and available resources. Do not enable billing.
- [ ] Deploy only after approval and account authorization; test actual hosted URL, download, hidden upload routes and mobile.
- [ ] Publish verified URL and release notes only after hosted smoke test. No fake URL, public post or release tag.
## Zero-cost hosting instructions (not executed)
Streamlit Community Cloud offers free hosting with resource limits and hibernation; availability and terms may change. Sign into https://share.streamlit.io and connect GitHub yourself. After merge approval, select Najla-alazri/nexora-ai, branch main, entrypoint app.py, Python 3.12 in Advanced settings. Do not set NEXORA_LOCAL_DATA or secrets. Root requirements.txt declares runtime dependencies. Deploy only synthetic mode; no real telemetry or personal details. If resources are insufficient, use local demo and do not upgrade to paid infrastructure. Docs: https://docs.streamlit.io/deploy/streamlit-community-cloud ; https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy ; https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app .
## Rollback
Record exact approved main SHA and release notes. If hosted demo fails, stop sharing it, remove/reboot as appropriate, fix on a new branch and obtain approval before merge. Do not force-push main or alter research snapshots.

# Workspace Backup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Protect local Workbench projects, messages, evidence, citations, revision history and uploaded attachments without interrupting native research.
**Architecture:** SQLite online snapshot plus immutable referenced attachment copies; bounded ZIP manifest with SHA-256; recovery into a new workspace, never overwrite.
**Tech Stack:** Python standard library, SQLite, React.
**Spec:** This plan. Explicit opt-in local automatic backups, default off. No cloud transfer, external datasets, engine checkpoint copies, provider credentials or installer cache. At most seven archives, 1 GiB uncompressed per archive, stop rather than delete. Backup directory remains on the same drive and is not disaster recovery.
**Review focus:** corrupted payload, missing attachment, path traversal, cross-project data integrity, concurrent SQLite writes, bounded capacity, no automatic destructive restoration.

- [ ] Implement tests for round-trip backup/recovery, corruption, missing file, archive limits, automatic schedule and consent.
- [ ] Implement workspace_backup.py with consistent SQLite snapshot, validated manifest, bounded writes and atomic restore directory promotion.
- [ ] Add Settings controls, explicit recovery confirmation and native-only hourly scheduler (one backup per 24h).
- [ ] Run backend, browser, production build and native candidate checks; record actual results.

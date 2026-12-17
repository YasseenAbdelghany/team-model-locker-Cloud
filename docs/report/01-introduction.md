# 1 · Introduction

*Draft by Ahmed Khaled Ahmed (CORE-01, #9) for Soha to integrate.*

## Problem

Student ML teams train on Colab or Kaggle, keep code on GitHub (which rejects files over 100 MB) and publish models elsewhere. The score lives in a notebook, the checkpoint in one place and the dataset in another. When a member reports F1 = 0.91, nobody can say which `best.ckpt` and which version of the data produced it, and the next run that saves `best.ckpt` silently replaces it.

## Users

| User | Needs |
|---|---|
| Team member | Upload datasets and checkpoints, record training runs with metrics, download one exact version |
| Team lead | Everything a member does, plus promoting the winning checkpoint to the release the team hands in |

## Scope

Team Model Locker is a small cloud service on AWS that keeps every version of a team's datasets and checkpoints, records which data produced which model and score, and shares one exact file through a short-lived private link. It does not train or serve models, and it uses **synthetic data and small files only**.

## Functional requirements

| ID | Requirement | Implemented by |
|---|---|---|
| F1 | Upload an artifact; uploading the same name again creates a new version, never an overwrite | Workflow 1 (APP-01) |
| F2 | Verify each upload (S3 version, size, SHA-256) before it can be used; failed uploads stay visible but unusable | Workflow 1 |
| F3 | List versions, download one exact version through a 15-minute link, restore an older version as the newest | Workflow 1 |
| F4 | Record a run on one committed dataset version and one committed checkpoint version, with validated metrics | Workflow 2 (B-01, APP-02a) |
| F5 | Rank runs on one dataset version by a metric; only a lead can promote a release | Workflow 2 (APP-02b) |
| F6 | Trace any score to the exact S3 versions of its data and model | `db/queries/trace.sql` |
| F7 | Every call except `/health` needs a personal bearer token; roles `member` and `lead` | APP-00 |

Non-functional: the stack comes back on its own after an EC2 stop/start, the database survives container recreation on a separate EBS volume, and nothing (database, API port, bucket) is reachable from the internet except through HTTPS on Caddy and presigned URLs.

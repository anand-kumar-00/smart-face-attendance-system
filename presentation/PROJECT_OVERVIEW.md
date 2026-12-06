# AI-Powered Smart Face Attendance System

## Introduction

This project is a web application for organizing classes, registering students, recording class attendance, and reviewing attendance history. A staff member can start an attendance session and use a camera to identify enrolled faces. The roster remains editable so a person can check or correct recognition results.

## Problem statement

Manual roll calls take class time and require attendance to be copied into records later. Paper or spreadsheet workflows can also make it harder to find a student's attendance history. Face recognition can speed up marking, but recognition errors and biometric privacy must be handled carefully.

## Proposed solution

The application combines a React browser interface with a FastAPI backend. The backend stores accounts, attendance data, and normalized face templates in MongoDB. It uses OpenCV's Haar cascade to find faces and LBPH to compare a captured face against templates loaded into a private in-memory matcher. The application sends a recognition result to the attendance page, where a staff member can review the roster before saving the session.

## Objectives

- Organize classes, subjects, schedules, and students in one application.
- Record attendance sessions with present, late, absent, or excused statuses.
- Offer face-based assistance while keeping manual roster correction available.
- Keep attendance data across restarts using MongoDB.
- Restrict each signed-in account to its own class, student, and session records.
- Provide attendance summaries, history, and CSV export.

## Main features in the code

- Staff signup and login, configured administrator bootstrap, logout, and protected application routes.
- Class and student create, read, update, and delete operations.
- Face enrollment with recorded consent, face matching, and biometric template deletion.
- Manual and scheduled attendance sessions, roster review, and saved attendance history.
- Dashboard summaries, report filters, and CSV export.
- HttpOnly browser session cookie, CSRF checks on browser writes, MongoDB persistence, and configurable Redis-backed rate limits.

## Important scope notes

The matcher is classical OpenCV LBPH face recognition, not a deep neural network. It does not perform liveness detection. A face match should be reviewed by a person. Scheduling is handled in the browser while the Attendance page is open. See [PROJECT_LIMITATIONS.md](PROJECT_LIMITATIONS.md) for deployment and verification limits.

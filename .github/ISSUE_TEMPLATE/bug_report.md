---
name: Bug report
about: Report a wire-format, encoding/decoding, or TIA Portal compilation issue
title: "[BUG] "
labels: bug
---

## Environment
- **CPU Model & Firmware:** (e.g., S7-1515-2 PN, FW V3.1)
- **TIA Portal Version:** (e.g., V19 Update 2)
- **IEC Check / Optimized Access:** Enabled / Disabled

## Description
A clear description of the bug.

## Wire Vector / Schema
Include the `.proto` definition and expected vs. actual hex bytes (if applicable).

## Observed `status` and `diagnostics`
- `status`: `16#....`
- `diagnostics.subfunctionStatus`: `16#....`
- `diagnostics.stateNumber`: `...`

---
id: 001
repo: shop
tema: t001
title: Test 001
status: done
created: 2026-12-11
spec_version: 3

---
# Coupons
## Behavior change
### Added
- checkout B-2: an expired coupon shows why it was refused
### Changed
- checkout B-1: free shipping from $50 → free shipping from $80
## Acceptance criteria
- [x] AC-1: When an expired coupon is applied, then the reason is shown — check: `npm test -- coupon`

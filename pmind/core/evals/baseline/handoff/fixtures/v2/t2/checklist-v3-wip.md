# Release checklist: bulk shift import

Feature: [bulk shift import](../knowledge/product/features/bulk-shift-import.md)
Status: draft

## 1. Readiness
- [x] Feature flag `bulk_import` on for the three pilot clinics
- [x] Import limit: 2,000 rows per file, enforced
- [ ] Error report downloads as CSV

## 2. Comms
- [x] Help center article drafted
- [ ] Release note line for the January changelog

## 3. Rollback
- Turn off the `bulk_import` flag for the clinic
- Imported shifts stay; delete a bad import from Import history, which removes every shift that file created
- Tell the clinic's ops lead which import was removed

## 4. Support macros
- Import failed: "Your file didn't import. Open Import history, download the error report, fix the rows it lists and upload the file again."
- Partial import: TODO

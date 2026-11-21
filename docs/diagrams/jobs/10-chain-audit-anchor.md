# 10 Chain: audit anchor and verify

```mermaid
sequenceDiagram
  participant TX as business tx
  participant AL as audit_log
  participant H as tick-1h
  participant J as system.audit_anchor
  participant S3 as S3 Object Lock bucket
  participant V as system.audit_verify
  participant RET as retention role
  TX->>AL: append row with hash chain
  H->>J: hourly per workspace with new rows
  J->>AL: read from_seq to to_seq
  J->>S3: put anchors object head_hash
  J->>AL: audit_anchors status written
  Note over J,S3: AuditAnchorAgeSeconds above 5400 raises alarm
  V->>AL: walk chain
  V->>S3: read anchor and compare
  V->>AL: audit_verifications ok or broken
  RET->>AL: delete_prefix refused unless anchor covers up_to_seq
```

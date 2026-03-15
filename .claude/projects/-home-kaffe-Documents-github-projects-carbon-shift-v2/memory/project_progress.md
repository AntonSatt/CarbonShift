---
name: project_progress
description: CarbonShift v2 roadmap progress — which phases are complete, in progress, or pending
type: project
---

## Roadmap Progress (as of 2026-03-15)

### Phase 1: Foundation — COMPLETE
- 1.1 Terraform State Parser — done
- 1.2 CLI Tool — done (scan, compare, report)
- 1.3 Multi-Cloud Provider Abstraction — done (base + AWS)
- 1.4 Broader Resource Coverage — done (14 AWS TF resource types: EC2, RDS, S3, Lambda, ALB/LB, NAT, EBS, EFS, DynamoDB, ElastiCache, ECS/Fargate, EKS, CloudFront)

### Phase 2: Real Data — 2.1 and 2.2 COMPLETE, 2.3 PENDING
- 2.1 Real-Time Carbon Intensity — done (Electricity Maps client, caching, --live flag)
- 2.2 Live Cloud Pricing — done (static AWS pricing, cost column in all formatters)
- 2.3 Cloud Account Connection — NOT STARTED (agreed: boto3 as optional extra)

### Phase 3: CI/CD Integration — NOT STARTED (next up)

## 72 tests passing, lint clean. All changes uncommitted (only initial commit exists).

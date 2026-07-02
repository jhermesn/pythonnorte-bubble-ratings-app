# pythonnorte-bubble-ratings-app

Comment-with-stars app for the CI/CD pipeline demo at **Python Norte 2026**.

Infra: [pythonnorte-bubble-ratings-infra](https://github.com/jhermesn/pythonnorte-bubble-ratings-infra)

## Setup

1. Deploy the infra repo first; its `provision` workflow publishes resource identifiers to SSM
   under `/pythonnorte-bubble-ratings/*`.
2. Add repo secret `AWS_APP_DEPLOY_ROLE_ARN`: an OIDC role scoped to read that SSM path,
   `lambda:UpdateFunctionCode`/`UpdateFunctionConfiguration`/`GetFunction`/`GetFunctionConfiguration`
   on the 4 Lambdas, `s3:PutObject`/`DeleteObject`/`ListBucket` on the frontend bucket, and
   `cloudfront:CreateInvalidation`.
3. Push to `main`; `cd.yml` deploys the Lambdas and syncs the frontend to S3.

## Local dev

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest --cov=src --cov-report=term-missing
```

# Playwright Browser Lambda

This project provides an AWS Lambda function that runs browser automation tasks using Playwright. The Lambda is containerized and can be run locally for development or deployed to AWS.

## Project Structure

- `main.py`: Entry point for local execution.
- `container/`: Contains Lambda source code and Dockerfile.
  - `lambda_function.py`: Lambda handler.
  - `playwright_service.py`: Playwright automation logic.
  - `requirements.txt`: Python dependencies.
- `tests/`: Test cases.
- `outputs/`: Stores output files.
- `.env.template`: Example environment variables.
- `scripts/`: Contains Lambda source code and Dockerfile.
   - `deploy.sh`: Deployment script.
   - `run-local-lambda.sh`: Script to run Lambda locally in Docker.
   - `create_iam_role.sh`: Script to create required IAM role.

## Prerequisites

- Docker
- AWS CLI (for deployment)
- Python 3.8+ (for local scripts)
- Playwright dependencies (installed via `requirements.txt`)

## Running Locally

1. **Build virtual python environemnt**
   ```sh
   python -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```sh
   pip install -r requirements-dev.txt
   ```

3. **Run Lambda in Docker:**
   ```sh
   scripts/run-local-lambda.sh
   ```

4. **Run locally for testing:**
   ```sh
   python main.py
   ```

## Deploying to AWS Lambda

1. **Build and deploy the container:**
   ```sh
   scripts/deploy.sh
   ```

2. **(Optional) Create IAM role:**
   ```sh
   scripts/create_iam_role.sh
   ```

## Output

Results are saved in the `outputs/` directory as `output.html` and `output.json`.

---

For questions, contact **Razak Adli Tama** at [razak@bcicentral.hubexo.com](mailto:razak@bcicentral.hubexo.com).
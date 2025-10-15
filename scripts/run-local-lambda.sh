#!/bin/bash
set -e  # Exit immediately if any command fails

# Name of the container
CONTAINER_NAME="lambda-playwright"
RIE_PATH="$(pwd)/aws-lambda-rie"

# Check for aws-lambda-rie binary
if [ ! -f "$RIE_PATH" ]; then
  echo "⚙️  aws-lambda-rie not found, downloading..."
  curl -Lo "$RIE_PATH" \
    https://github.com/aws/aws-lambda-runtime-interface-emulator/releases/latest/download/aws-lambda-rie
  chmod +x "$RIE_PATH"
  echo "✅ aws-lambda-rie downloaded successfully."
else
  echo "✅ aws-lambda-rie found."
fi

# Copy .env.template to .env if missing
if [ ! -f "./.env" ]; then
  if [ -f "./.env.template" ]; then
    echo "📄 .env not found — copying from .env.template..."
    cp ./.env.template ./.env
    echo "✅ .env created successfully."
  else
    echo "⚠️  .env.template not found — skipping .env creation."
  fi
else
  echo "✅ .env already exists."
fi

# Kill and remove previous container if exists
echo "🧹 Removing previous container if exists..."
docker rm -f "$CONTAINER_NAME" 2>/dev/null || true

# Build the Docker image for amd64 platform
echo "🐳 Building Docker image..."
docker build --platform linux/amd64 -t docker-image:test ./container

# Run new container attached (so you see logs)
echo "🚀 Starting local Lambda container..."
echo "✅ Local Lambda container is running on http://localhost:9000/2015-03-31/functions/function/invocations"
docker run -p 9000:8080 \
  --name "$CONTAINER_NAME" \
  -v "$RIE_PATH:/aws-lambda-rie" \
  --entrypoint /aws-lambda-rie \
  docker-image:test \
  python -m awslambdaric lambda_function.handler

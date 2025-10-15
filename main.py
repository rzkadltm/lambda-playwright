"""
Lambda Function Invoker
Invokes AWS Lambda functions either locally or remotely with AWS IAM authentication.
"""

import json
import os
from enum import Enum
from typing import Dict, Optional, Tuple

import requests
from dotenv import load_dotenv
from requests_aws4auth import AWS4Auth
import os

os.makedirs("outputs", exist_ok=True)


class Endpoint(Enum):
    """Supported Lambda endpoints."""

    VISIT = "/visit"
    RENDER_HTML = "/render-html"

    @classmethod
    def from_path(cls, path: str) -> Optional["Endpoint"]:
        """Get Endpoint enum from path string or return None."""
        try:
            normalized_path = path if path.startswith("/") else f"/{path}"
            for endpoint in cls:
                if endpoint.value == normalized_path:
                    return endpoint
            return None
        except (AttributeError, TypeError):
            return None

    @classmethod
    def get_valid_endpoints(cls) -> str:
        """Get comma-separated list of valid endpoint names."""
        return ", ".join(e.value for e in cls)


class Config:
    """
    Configuration management for Lambda invocation.

    Args:
        endpoint_name: The name of the endpoint to invoke (default: "visit").
        debug: If True, invoke local Lambda container without AWS IAM auth (default: False).

    Raises:
        ValueError: If required AWS credentials are missing in the .env file.
    """

    def __init__(self, endpoint_name: str = "visit", debug: bool = False):
        load_dotenv()

        self.aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
        self.aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
        self.aws_region = os.getenv("AWS_REGION", "ap-southeast-1")
        self.debug = os.getenv("DEBUG", "false").lower() == "true"
        self.endpoint_name = endpoint_name.lower() or "visit"
        self.lambda_url = f"https://k2rxfacizgtgvwo23zv6im3x2m0gzfdb.lambda-url.ap-southeast-1.on.aws/{self.endpoint_name}"

        self._validate()

    def _validate(self):
        """Validate required configuration."""
        if self.debug:
            return
        if not self.aws_access_key_id or not self.aws_secret_access_key:
            raise ValueError("AWS credentials not found in .env file")

    def print_config(self):
        """Print configuration for debugging."""
        print(f"DEBUG mode: {self.debug}")
        print(f"Selected endpoint: {Endpoint.from_path(self.endpoint_name).value}")
        print(f"AWS_ACCESS_KEY_ID: {self.aws_access_key_id}")
        print(
            f"AWS_SECRET_ACCESS_KEY: {'****' if self.aws_secret_access_key else None}"
        )


class LambdaInvoker:
    """Handles Lambda function invocation."""

    LOCAL_INVOKE_URL = "http://localhost:9000/2015-03-31/functions/function/invocations"

    def __init__(self, config: Config):
        self.config = config
        self.endpoint = Endpoint.from_path(config.endpoint_name)

    def _build_request_params(
        self, payload: Dict
    ) -> Tuple[str, Dict, Optional[AWS4Auth]]:
        """Build URL, payload, and auth based on debug mode."""
        if self.config.debug:
            url = self.LOCAL_INVOKE_URL
            modified_payload = {"rawPath": self.endpoint.value, **payload}
            auth = None
        else:
            url = self.config.lambda_url
            modified_payload = payload
            auth = AWS4Auth(
                self.config.aws_access_key_id,
                self.config.aws_secret_access_key,
                self.config.aws_region,
                "lambda",
            )

        return url, modified_payload, auth

    def invoke(self, payload: Dict) -> requests.Response:
        """Invoke the Lambda function with the given payload."""
        url, modified_payload, auth = self._build_request_params(payload)
        headers = {"Content-Type": "application/json"}

        print(f"\nPayload: {modified_payload}")
        print(f"Invoking Lambda at: {url}")

        try:
            response = requests.post(
                url, json=modified_payload, headers=headers, auth=auth
            )
            return response
        except Exception as e:
            print(f"❌ Request failed: {e}")
            raise


class ResponseHandler:
    """Handles Lambda response processing and output."""

    @staticmethod
    def handle_response(response: requests.Response):
        """Process and print Lambda response."""
        print(f"\nResponse Status Code: {response.status_code}")
        if response.status_code == 200:
            ResponseHandler._handle_success(response)
        elif response.status_code == 403:
            ResponseHandler._handle_auth_error()
        else:
            ResponseHandler._handle_error(response)

    @staticmethod
    def _handle_success(response: requests.Response):
        """Handle successful response."""
        try:
            response_data = response.json()
            html = ""
            with open("outputs/output.json", "w", encoding="utf-8") as f:
                json.dump(response_data, f, indent=2, ensure_ascii=False)
            if "body" in response_data:
                response_data = json.loads(response_data["body"])

            html = response_data.get("html", "")
            print("Message: ", response_data.get("message", "No message"))
            print("url: ", response_data.get("url", "No URL"))
            print("attempt: ", response_data.get("attempt", "N/A"))
            print("html length: ", len(html))
            with open("outputs/output.html", "w") as f:
                f.write(html)
            print("✅ Response saved to outputs/output.json and outputs/output.html")
        except json.JSONDecodeError:
            print("\n⚠️  Response not JSON-formatted.")

    @staticmethod
    def _handle_auth_error():
        """Handle authentication error."""
        print("\n⚠️  Authentication failed. Make sure:")
        print("1. Function URL Auth type is set to AWS_IAM")
        print("2. IAM user has lambda:InvokeFunctionUrl permission")
        print("3. Access key and secret key in .env are correct")

    @staticmethod
    def _handle_error(response: requests.Response):
        """Handle general error response."""
        print(f"\n❌ Request failed with status code: {response.status_code}")
        print(f"Response content: {response.text}")


def main():
    """Main execution function."""
    ENDPOINT_NAME = "visit"  # Change to "render-html" to test the other endpoint

    try:
        config = Config(endpoint_name=ENDPOINT_NAME)
        config.print_config()

        payload = {
            "url": "https://2captcha.com/demo/recaptcha-v3",
            "html_content": "<h1>Hello World</h1>",
            "actions": [
                {
                    "type": "click",
                    "selector": "button._actionsItem_r29c9_41 _button_1cbf7_1 _buttonPrimary_1cbf7_40 _buttonMd_1cbf7_30",
                },
                {"type": "sleep", "duration": 10},
            ],
        }

        invoker = LambdaInvoker(config)
        response = invoker.invoke(payload)
        ResponseHandler.handle_response(response)
    except Exception as e:
        print(f"❌ An error occurred while invoking the Lambda function: {e}")
        exit(1)


if __name__ == "__main__":
    main()

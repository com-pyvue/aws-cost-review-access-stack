#!/usr/bin/env python3
"""Open a temporary customer AWS Console session from a PyVue AWS profile."""

import argparse
import getpass
import json
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
import warnings
import webbrowser


FEDERATION_ENDPOINT = "https://signin.aws.amazon.com/federation"
SUPPORT_CONSOLE = "https://support.console.aws.amazon.com/support/home"


class ConsoleError(Exception):
    """An error safe to display without exposing session data."""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def assume_role(profile, role_arn, region, external_id):
    request = {
        "RoleArn": role_arn,
        "RoleSessionName": "pyvue-cur-setup",
        "ExternalId": external_id,
    }
    try:
        # AWS CLI may consume piped stdin before loading --cli-input-json.
        # Use an owner-only file that closes as soon as the command returns.
        with NamedTemporaryFile(mode="w", encoding="utf-8") as payload:
            json.dump(request, payload)
            payload.flush()
            result = subprocess.run(
                [
                    "aws", "--profile", profile, "--region", region,
                    "--endpoint-url", f"https://sts.{region}.amazonaws.com",
                    "--output", "json", "--no-cli-pager", "--no-cli-auto-prompt",
                    "sts", "assume-role", "--cli-input-json", "file://" + payload.name,
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=30,
            )
    except FileNotFoundError:
        raise ConsoleError("Install AWS CLI v2 and make it available on PATH.") from None
    except (subprocess.SubprocessError, OSError):
        raise ConsoleError("AWS STS could not assume the setup role. Check your profile, role ARN, and external ID.") from None

    try:
        credentials = json.loads(result.stdout)["Credentials"]
        session = {
            "sessionId": credentials["AccessKeyId"],
            "sessionKey": credentials["SecretAccessKey"],
            "sessionToken": credentials["SessionToken"],
        }
        if not all(isinstance(value, str) and value for value in session.values()):
            raise ValueError()
        return session
    except (ValueError, TypeError, KeyError):
        raise ConsoleError("AWS STS returned an invalid session.") from None


def federation_login(session, region):
    # POST keeps temporary credentials out of the request URL.
    data = urlencode({"Action": "getSigninToken", "Session": json.dumps(session)}).encode()
    request = Request(FEDERATION_ENDPOINT, data=data, method="POST")
    try:
        with build_opener(NoRedirects()).open(request, timeout=20) as response:
            token = json.loads(response.read(32768))["SigninToken"]
        if not isinstance(token, str) or not token:
            raise ValueError()
    except (URLError, OSError, ValueError, KeyError, TypeError):
        raise ConsoleError("AWS federation could not create a console sign-in token.") from None

    parameters = {
        "Action": "login",
        "Issuer": "https://pyvue.co/",
        "Destination": SUPPORT_CONSOLE + "?" + urlencode({"region": region}),
        "SigninToken": token,
    }
    return FEDERATION_ENDPOINT + "?" + urlencode(parameters)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, help="Your local AWS CLI profile")
    parser.add_argument("--role-arn", required=True, help="The customer's setup role ARN")
    parser.add_argument("--region", default="us-east-1", help="AWS Region (default us-east-1)")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"arn:aws:iam::[0-9]{12}:role/[A-Za-z0-9_+=,.@/-]+", args.role_arn):
        parser.error("--role-arn must be an IAM role ARN in the commercial AWS partition")
    if not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-[0-9]+", args.region) or args.region.startswith(("cn-", "us-gov-", "us-iso")):
        parser.error("--region must be a commercial AWS Region")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            external_id = getpass.getpass("Customer external ID: ").strip()
        if not re.fullmatch(r"[A-Za-z0-9+=,.@:/_-]{16,1224}", external_id):
            raise ConsoleError("Enter the external ID supplied for this customer.")
        session = assume_role(args.profile, args.role_arn, args.region, external_id)
        login_url = federation_login(session, args.region)
        try:
            opened = webbrowser.open(login_url, new=2)
        except (webbrowser.Error, OSError):
            opened = False
        if not opened:
            raise ConsoleError("Could not open the default browser. Open your browser and retry.")
    except (getpass.GetPassWarning, EOFError):
        print("Run this command in an interactive terminal for hidden input.", file=sys.stderr)
        return 1
    except ConsoleError as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("AWS Console sign-in cancelled.", file=sys.stderr)
        return 1

    print("Opened the AWS console. Confirm you are in the intended customer account.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

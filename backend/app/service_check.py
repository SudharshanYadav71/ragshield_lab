"""Single local check for a service supervisor. No API token is required."""

import argparse
import ssl

import httpx


def check(client, minimum=20, error_pct=5, limited_pct=20):
    for endpoint, expected in (("livez", "live"), ("readyz", "ready")):
        try:
            response = client.get("/" + endpoint)
            if response.status_code != 200 or response.json() != {"status": expected}:
                return 2, f"Critical | {endpoint} failed"
        except (httpx.HTTPError, ValueError):
            return 2, f"Critical | {endpoint} unavailable"
    try:
        metrics = client.get("/metrics").raise_for_status()
        values = {}
        for line in metrics.text.splitlines():
            if line.startswith("ragshield_window_"):
                name, value = line.split()
                if name in values or not value.isascii() or not value.isdecimal():
                    raise ValueError
                values[name] = int(value)
        total = values["ragshield_window_requests"]
        errors = values["ragshield_window_errors"]
        limited = values["ragshield_window_limited"]
        if errors + limited > total:
            raise ValueError
    except (httpx.HTTPError, KeyError, ValueError):
        return 3, "Unknown | missing or invalid metrics"
    report = f"{total} requests, {errors} server errors, {limited} rate limited"
    if total >= minimum and (
        errors * 100 >= total * error_pct or limited * 100 >= total * limited_pct
    ):
        return 1, "Warning | " + report
    return 0, "Ready | " + report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--ca", help="PEM trust bundle for the local service")
    parser.add_argument("--minimum", type=int, default=20)
    parser.add_argument("--error-pct", type=int, default=5)
    parser.add_argument("--limited-pct", type=int, default=20)
    args = parser.parse_args()
    if not (
        1 <= args.port <= 65535
        and args.minimum > 0
        and 0 < args.error_pct <= 100
        and 0 < args.limited_pct <= 100
    ):
        parser.error(
            "Choose a valid port, a positive minimum and percentages from 1 to 100"
        )
    try:
        context = ssl.create_default_context(cafile=args.ca)
    except (OSError, ValueError):
        print("Unknown | certificate trust configuration unavailable")
        return 3
    with httpx.Client(
        base_url=f"https://127.0.0.1:{args.port}",
        verify=context,
        trust_env=False,
        timeout=5,
    ) as client:
        code, message = check(client, args.minimum, args.error_pct, args.limited_pct)
        print(message)
        return code


if __name__ == "__main__":
    raise SystemExit(main())

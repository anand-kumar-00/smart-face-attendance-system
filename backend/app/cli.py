"""Explain how to configure an administrator for process-local RAM storage."""


def main() -> None:
    raise SystemExit(
        "Admin CLI operations cannot access a running process-local RAM store. "
        "Set ADMIN_EMAIL, ADMIN_NAME, and ADMIN_PASSWORD before starting the backend. "
        "Restarting the backend clears all accounts and application data."
    )


if __name__ == "__main__":
    main()

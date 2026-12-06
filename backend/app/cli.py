"""Explain how to configure an administrator for the MongoDB-backed backend."""


def main() -> None:
    raise SystemExit(
        "Admin CLI operations cannot access a running MongoDB connection directly. "
        "Set ADMIN_EMAIL, ADMIN_NAME, and ADMIN_PASSWORD before starting the backend. "
        "The configured administrator is synchronized in MongoDB at startup."
    )


if __name__ == "__main__":
    main()

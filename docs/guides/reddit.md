# Reddit OAuth Setup

The Reddit scanner requires approved access to the Reddit Data API and a confidential application (web or script). Request access and review the current terms in the [official Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki). Configure these environment variables before starting OSINT-D2:

```bash
export REDDIT_CLIENT_ID='your-app-client-id'
export REDDIT_CLIENT_SECRET='your-app-client-secret'
export REDDIT_USER_AGENT='linux:osint-d2:1.0 (by /u/your_reddit_username)'
```

Use a unique, descriptive User-Agent containing your Reddit username, and keep the client secret private — never commit it to a repository.

The scanner requests a token using the OAuth2 `client_credentials` flow and queries `oauth.reddit.com`. If credentials are missing or token acquisition fails, Reddit is skipped with a warning; that does not mean the account does not exist. Rate limits, permissions, and availability depend on Reddit. Reference: [Reddit OAuth2 documentation](https://github.com/reddit-archive/reddit/wiki/OAuth2#application-only-oauth).

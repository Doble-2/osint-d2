# Acceso a Reddit

El scanner de Reddit requiere acceso aprobado a la API de datos de Reddit y una aplicación confidencial (web o script). Solicita acceso y consulta las condiciones vigentes en la [documentación oficial](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki). Configura estas variables de entorno antes de iniciar OSINT-D2:

```sh
export REDDIT_CLIENT_ID='id de la aplicación'
export REDDIT_CLIENT_SECRET='secreto de la aplicación'
export REDDIT_USER_AGENT='linux:osint-d2:1.0 (by /u/tu_usuario)'
```

Usa un User-Agent único y descriptivo, con tu usuario de Reddit, y protege el secreto; no lo subas al repositorio. El scanner solicita un token mediante el flujo `client_credentials` y usa `oauth.reddit.com`. Si faltan credenciales o falla la obtención del token, se omite Reddit y se muestra una advertencia; ello no demuestra que la cuenta no exista. Los límites, permisos y disponibilidad dependen de Reddit. Referencia: [OAuth2 de Reddit](https://github.com/reddit-archive/reddit/wiki/OAuth2#application-only-oauth).

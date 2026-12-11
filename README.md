# Travelt TO China

## Run locally with Node.js

```sh
npm start
```

The original Node.js server stores local requests in `travel.db`.

## Run/deploy on Cloudflare Workers

1. Install the project dependencies with `npm install`.
2. Create the production D1 database with `npm run cf:d1:create`.
3. Copy the `database_id` from Wrangler's output into `wrangler.jsonc`.
4. Apply the D1 schema with `npm run cf:d1:migrate:remote`.
5. Set the required secrets:

   ```sh
   npx wrangler secret put SESSION_SECRET
   npx wrangler secret put ADMIN_USERNAME
   npx wrangler secret put ADMIN_PASSWORD
   ```

   Use a long, unique random value for `SESSION_SECRET` and a strong admin password.
6. Preview with `npm run cf:dev` or deploy with `npm run cf:deploy`.

The Worker uses D1 for requests and the `public/` directory for static assets. The existing local `travel.db` is not uploaded or copied into D1 automatically.

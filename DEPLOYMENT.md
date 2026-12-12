# BrightKit deployment

## Render

1. Create a Render account and connect this folder as a Git repository.
2. Render Blueprint will read `render.yaml`.
3. Set `PAYPAL_CLIENT_ID` and `PAYPAL_CLIENT_SECRET` in Render Environment.
4. Keep `PAYPAL_ENVIRONMENT=sandbox` until live PayPal business credentials are verified.
5. Deploy and open the generated HTTPS URL.

## Required public launch steps

- Use a real domain and HTTPS certificate (provided by Render).
- Set a strong `BRIGHTKIT_SECRET`.
- Connect verified PayPal credentials only after policy, fraud, and tax review.
- Configure backups for `/var/data/brightkit.db`.
- Replace SQLite with managed PostgreSQL before high traffic.
- Remove demo-mode payout behavior before real-money launch.

## Admin

After deployment, run `setup_admin.py` through the service shell or adapt the script to create the production administrator.

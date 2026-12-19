### Sarkarneel531 Erp

Neel Sarkar customisations

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch HEAD
bench install-app sarkarneel531_erp
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/sarkarneel531_erp
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit

## Put it on Frappe Cloud

1. Frappe Cloud → **Benches → New** (a private bench), Frappe version 16.
2. In the bench: **Apps → Add App → ERPNext**, then **Add App → Add from GitHub** and pick this repository, branch `main`. Deploy.
3. Make a site on that bench with **both** apps: ERPNext and this one.
4. Open the site. The setup wizard is already done. The site has:
   - the companies RG Spare (RGS), RG Panel (RGP) and RG Shop-1 (RGSH), each with its own warehouse and cost centre
   - the store settings (sharing, negative stock, over billing, units, hidden boxes)
   - the logins `storea.test@example.com`, `storeb.test@example.com` and `storec.test@example.com`, each limited to its own store
5. Log in as Administrator, open each store user and fill in **New Password**. No password is kept in this repository.
   (Or, before adding this app to a site, put `store_login_password` in the site's config: the three logins are made with it.
   Remove it from the config afterwards.)
6. Items: log in as the store and use **Item → Upload items**.

The automatic setup runs only on an empty site. A site that already has other companies is left as it is. If it could not finish,
the reason is in the Error Log and the next migrate tries again.

## Install on Ubuntu 24.04 (also Windows 11 with WSL2)

```
git clone https://github.com/btw20debnil/vibeerp-sarkarneel531-erp.git
cd vibeerp-sarkarneel531-erp && bash install.sh
```

Makes a Frappe 16 bench in `~/rgspare-bench` with ERPNext, this app and an empty site `rgspare.localhost`. Start it with
`~/rgspare-bench/start.sh` and open http://localhost:8000. Items are loaded afterwards with Item > Upload items.

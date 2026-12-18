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

## Install on Ubuntu 24.04 (also Windows 11 with WSL2)

```
git clone https://github.com/btw20debnil/vibeerp-sarkarneel531-erp.git
cd vibeerp-sarkarneel531-erp && bash install.sh
```

Makes a Frappe 16 bench in `~/rgspare-bench` with ERPNext, this app and an empty site `rgspare.localhost`. Start it with
`~/rgspare-bench/start.sh` and open http://localhost:8000. Items are loaded afterwards with Item > Upload items.

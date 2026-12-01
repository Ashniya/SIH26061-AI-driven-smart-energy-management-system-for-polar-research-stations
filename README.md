# POLARGRID: AI-Driven Smart Energy Management System for Polar Research Stations

**Smart India Hackathon 2026 | Problem Statement SIH26061 | Ministry of Earth Sciences (MoES)**  
**Team: ByteForce**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Django 5.1+](https://img.shields.io/badge/django-5.1+-092e20.svg)](https://www.djangoproject.com/)
[![HiGHS Solver](https://img.shields.io/badge/solver-HiGHS%20MILP-orange.svg)](https://highs.dev/)
[![Docker](https://img.shields.io/badge/docker-ready-2496ed.svg)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 1. Project Overview & Working Principle

**POLARGRID** is an advisory, AI-driven smart microgrid management system designed specifically for the extreme conditions of polar research stations such as India's **Maitri** (Antarctica), **Bharati** (Antarctica), and **Himadri** (Svalbard, Arctic).

### The Challenge
Polar research stations operate in harsh, isolated environments characterized by:
* **Extreme Sub-Zero Temperatures:** Cause severe cold-temperature capacity derating of battery banks.
* **Severe Polar Blizzards & High Winds:** Require automatic turbine feathering and safety shutdown ($\ge 25\text{ m/s}$) to prevent structural damage.
* **Polar Day vs. Polar Night:** Extreme seasonal swings between 24-hour sunlight (summer solar surplus) and continuous polar night (total reliance on wind and diesel).
* **Fuel Logistics & Environmental Impact:** Delivering Antarctic-grade diesel is prohibitively expensive (335+ INR/L) and carbon-heavy.

### How POLARGRID Works
1. **Weather & Load Forecasting:** Ingests environmental telemetry (solar irradiance, wind speed, ambient temperature) and station electrical demand profiles using gradient-boosted ML models and persistence baselines.
2. **HiGHS Mixed-Integer Linear Programming (MILP) Dispatch:** Solves a 24-hour unit-commitment and dispatch problem every 6 hours to minimize diesel fuel consumption and genset starts while strictly preventing unserved energy.
3. **Polar Physics Constraints:**
   * **Cold-Temperature Battery Derating:** Automatically scales effective battery capacity based on ambient temperature ($C_{eff}(T) = C_{nom} \cdot \max(0.60, 1.0 - 0.008 \cdot \max(0, 15 - T_{ambient}))$).
   * **Blizzard Safety Cut-Out:** Winds above $25\text{ m/s}$ trigger safety cut-outs on wind turbines.
   * **Dynamic Blizzard Reserve:** Allocates adaptive spinning reserves based on wind variability ($\alpha_{wind} \in [0.30, 0.70]$).
   * **Minimum Genset Loading & Run-Time:** Prevents wet-stacking and soot build-up (minimum 30% load) and enforces a minimum 3-hour run-time to prevent thermal shock.
4. **Rule-Based Fallback Controller:** If sensors disconnect or optimization fails, the system immediately switches to a fail-safe heuristic controller.
5. **Interactive Full-Stack Web Interface:** Station commanders and operators monitor real-time telemetry, 24-hour dynamic power charts, battery state of charge (SoC), safety alerts, and trigger optimizations on demand.
   Station charts use saved telemetry when available; otherwise, they show clearly labelled Open-Meteo weather-based estimates, not actual meter readings.

---

## 2. Tools & Tech Stack

| Domain | Technology / Tool | Purpose |
| :--- | :--- | :--- |
| **Web Framework** | **Django 5.1+ / 6.0** | Full-stack web application, ORM, authentication, admin |
| **Mathematical Optimization** | **SciPy / HiGHS** | 24-hour MILP unit commitment and energy dispatch solver |
| **Forecasting & ML** | **Scikit-Learn, NumPy** | Gradient-boosted load and renewable generation forecasting |
| **Frontend / UI** | **Django Templates, CSS3, Chart.js** | Polar-themed responsive dark UI, dynamic telemetry graphs |
| **Database** | **SQLite** (Dev) / **PostgreSQL** (Prod) | Station assets, time-series energy readings, audit logs |
| **Containerization** | **Docker & Docker Compose** | Multi-container deployment (Web + PostgreSQL + Volumes) |
| **Infrastructure as Code** | **Terraform** | Automated cloud infrastructure & security group provisioning |
| **Configuration Management** | **Ansible** | Automated edge node provisioning and application deployment |
| **System Monitoring** | **Nagios** | Real-time monitoring of service health, battery SoC, solver time |
| **Automated Testing** | **pytest, pytest-django** | Full suite of 26 Django tests and physical executor tests |

---

## 3. Quickstart & How to Run Step-by-Step

### Prerequisites
* Python 3.11, 3.12, 3.13, or 3.14
* Git

### Step 1: Clone the Repository
```bash
git clone https://github.com/Ashniya/SIH26061-AI-driven-smart-energy-management-system-for-polar-research-stations.git
cd SIH26061-AI-driven-smart-energy-management-system-for-polar-research-stations
```

### Step 2: Create and Activate a Virtual Environment
```bash
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1

# Linux / macOS
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Optional: Configure Google Sign-In
Google Sign-In requires an OAuth client from the Google Cloud Console. Create a
Web application OAuth client, add `http://127.0.0.1:8000` as an authorized
JavaScript origin and `http://127.0.0.1:8000/accounts/google/callback/` as an
authorized redirect URI. Copy `.env.example` to `.env` and set
`GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` to the values from
Google Cloud Console. Keep `.env` private and do not commit it. Until both
values are configured, Google Sign-In will be shown as unavailable; password
sign-in remains available.

### Step 4: Run Database Migrations
```bash
python manage.py migrate
```

### Step 5: Seed Demo Polar Research Stations & Telemetry
```bash
python manage.py seed_demo_stations
```
*Populates Maitri (Antarctica), Bharati (Antarctica), and Himadri (Arctic) with sample renewable capacities and battery specs.*

### Step 6: Run the Verification Tests
```bash
# Run Django application tests (26 tests across accounts, stations, energy, alerts, forecasting)
python manage.py test

# Run microgrid physics & simulation tests
pytest tests/
```

### Step 7: Launch the Development Server
```bash
python manage.py runserver 127.0.0.1:8000
```
Open **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)** in your browser.

---

## 4. Default Credentials & Key URL Routes

### Login Credentials
* **Username:** `admin`
* **Password:** `PolarGrid2026!`
* *(Role: Administrator / Full Access)*

### Application Direct Links

| Page | URL | Description |
| :--- | :--- | :--- |
| **Landing / Login** | `/accounts/login/` | Polar-themed authentication gateway |
| **Energy Dashboard** | `/energy/dashboard/` | Station cards, real-time metrics, KPI counters |
| **Stations Directory** | `/stations/` | Overview of all managed polar stations |
| **Station Detail** | `/stations/BHAR/` | Interactive Chart.js generation/load curves & trigger |
| **Optimization History** | `/energy/optimizations/` | Historical MILP run results, solve time, & costs |
| **Alerts Center** | `/alerts/` | Active blizzard warnings, battery alerts & resolution |
| **Forecasting** | `/forecasting/BHAR/` | Solar, wind, and demand forecast horizons |
| **Django Admin** | `/admin/` | Complete ORM database back-office |
| **Health Probe** | `/health/` | Public monitoring probe (`{"status": "ok"}`) |

---

## 5. Mathematical Formulation

### Decision variables ($t \in \{0, \dots, T-1\}$)
- $u_i(t) \in \{0, 1\}$: Binary status of genset $i \in \{1, 2\}$ (1 = ON, 0 = OFF)
- $v_i(t) \in \{0, 1\}$: Startup detection ($v_i(t) \ge u_i(t) - u_i(t-1)$)
- $P_{g,i}(t) \in [0, 80]$: Active power output of genset $i$ (kW)
- $P_{chg}(t), P_{dis}(t) \in [0, 100]$: Battery charge/discharge power (kW)
- $SoC(t) \in [0.20, 0.95]$: Battery state of charge
- $P_{def}(t) \in [0, 25]$: Flexible load allocated to snow-melter/water-maker (kW)
- $P_{curt}(t), P_{uns}(t) \ge 0$: Curtailment and unserved slack variables

### Objective Function
$$\min \sum_{t=0}^{T-1} \left[ \sum_{i=1}^2 \left( F_{0,i} u_i(t) + k_i P_{g,i}(t) + C_{start} v_i(t) \right) + C_{deg} (P_{chg}(t) + P_{dis}(t)) + 10000 P_{uns}(t) + 0.02 P_{curt}(t) \right]$$

Where:
* $F_{0,i} = 4.5\text{ L/h}$ (idle fuel consumption)
* $k_i = 0.235\text{ L/kWh}$ (marginal fuel consumption)
* $C_{start} = 3.5\text{ L-eq}$ (startup penalty)
* $C_{deg} = 0.015$ (battery cycle degradation penalty)

### Polar Microgrid Constraints
* **Power Balance:**
  $$\sum_{i=1}^2 P_{g,i}(t) + P_{wind}(t) + P_{pv}(t) + P_{dis}(t) - P_{chg}(t) - P_{def}(t) - P_{curt}(t) + P_{uns}(t) = P_{crit}(t)$$
* **Minimum Genset Loading:** $P_{g,i}(t) \ge 24 \cdot u_i(t)$ (30% load prevents wet stacking / carbon soot)
* **Minimum Run-Time:** $\sum_{\tau=t}^{\min(t+2, T-1)} u_i(\tau) \ge 3 \cdot v_i(t)$ (3 hours minimum run to avoid thermal shock)
* **Cold Battery Derating:** $C_{eff}(T) = C_{nom} \cdot \max(0.60, 1.0 - 0.008 \cdot \max(0, 15 - T_{ambient}))$
* **Dynamic Blizzard Reserve:** $R_{req}(t) = 0.12 P_{crit}(t) + 0.25 P_{pv}(t) + \alpha_{wind}(v_{wind}) P_{wind}(t)$, where $\alpha_{wind} \in [0.30, 0.70]$
* **Blizzard Safety Cut-Out:** $P_{wind}(v) = 0\text{ kW}$ when $v_{wind} \ge 25\text{ m/s}$ (turbines lock & feather)

---

## 6. Production DevOps Deployment

### Option A: Docker Compose
```bash
docker-compose up --build -d
docker-compose exec web python manage.py migrate
docker-compose exec web python manage.py seed_demo_stations
```

### Option B: Terraform Cloud Provisioning
```bash
cd terraform
terraform init
terraform plan
terraform apply
```

### Option C: Ansible Automation
```bash
ansible-playbook -i ansible/inventory/hosts.ini ansible/site.yml
```

### Option D: Nagios Infrastructure Monitoring
Configuration definitions are available in `monitoring/nagios/`:
* `hosts.cfg`: Defines the polar edge server nodes.
* `services.cfg`: Monitors web response, HTTP `/health/`, battery SoC drops below 20%, and solver latency.
* `commands.cfg`: Nagios check plugins.

---

## 7. Project Architecture & Directory Layout

```
├── accounts/                  # Authentication & custom UserProfile roles
├── alerts/                    # Polar alert models, views, and context processors
├── ansible/                   # Automated deployment playbooks
├── config/                    # Django root settings, urls, wsgi, asgi
├── docs/                      # Scientific evaluation & architecture documentation
├── energy/                    # Energy dashboard, optimizer wrapper services, views
├── forecasting/               # Renewable & demand forecasting models & views
├── monitoring/nagios/         # Nagios host, service, and command monitoring configs
├── polar_ems/                 # Core mathematical engine (HiGHS MILP, physics, executor)
├── static/                    # Polar dark-themed CSS, JS assets
├── stations/                  # Station models, management commands (seed_demo_stations)
├── templates/                 # Reusable HTML5 templates with Chart.js integration
├── terraform/                 # Infrastructure as Code cloud provisioning
├── tests/                     # Unit test suites
├── Dockerfile                 # Container image specification
├── docker-compose.yml         # Multi-service production stack
├── manage.py                  # Django management script
└── requirements.txt           # Project Python dependencies
```

---

## 8. License & Attribution

Developed for **Smart India Hackathon 2026** under the **Ministry of Earth Sciences (MoES)** problem statement **SIH26061**.  
Distributed under the **MIT License**.

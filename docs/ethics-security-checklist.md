# Ethics, security, privacy and sustainability checklist (Output 3, LO3)

Go through this now, and again before you hand in. Each item needs a sentence in your report: what the risk is, and what your design does about it.

Status on 29 November 2026. Each item below says what the risk is, what my design does about it, and where the evidence is. "Not built" marks what a real deployment would still need.

## Data protection (R5, R7)
- [x] **No real patient data anywhere: simulated, synthetic or open and anonymised only.** Every patient, reading and label comes from my own simulator (`simulator/`, `data/DATA_CARD.md`). The 60 dashboard patients have made-up names, and the only identifier that travels over MQTT is a pseudonymous ID (`P001`). No name, address or NHS number is ever sent.
- [x] **Health data is *special category* data under UK GDPR. Which principles would a real MedLink system have to meet (lawful basis, data minimisation, storage limitation, security)?**
  - **Lawful basis:** a real system would need two conditions. One is Article 6(1)(e), a task in the public interest. The other is Article 9(2)(h), the provision of health care, with care delivered under a professional's duty of confidentiality (UK GDPR, art. 9(2)(h); Data Protection Act 2018, sch. 1).
  - **Impact assessment:** because the processing is large-scale health monitoring, a Data Protection Impact Assessment would be required before the pilot starts.
  - **Data minimisation and security:** see the next items.
  - **Accuracy:** impossible values are rejected rather than stored as if real.
  - **Accountability:** the access log and the threshold audit record who did what.
- [x] **Do I collect only the data the system needs?** Each reading holds six vitals, the time and a pseudonymous patient ID. Glucose is kept only for patients with diabetes; for anyone else the API sets it to empty even if a device sends it (`app/ingest.py`). Clinicians see a name, age and conditions, which they need to judge an alert. Devices never send these: they live only in the API's database.
- [x] **How long are readings and alerts kept, and who can delete them?** In the prototype everything is kept, and only someone with access to the server can delete the database. One reading takes about 300 bytes: 19,574 readings filled 5.8 MB. At the real rate of one reading a minute, 60 patients would produce about 31.5 million readings, or about 9.4 GB, a year.
  - **Not built:** a retention rule, for example one that keeps raw readings for 90 days, then hourly summaries, and keeps alerts for as long as the clinical record. Under the NHS Records Management Code of Practice, the retention period would be set by MedLink's records manager.

## Security (R5)
- [x] **Clinicians log in, and can see only their own patients. A patient view shows only that patient. Tested?** Yes, and the API enforces it rather than the browser.
  - Every patient route answers 403 "This patient is not on your list" unless the patient is assigned to the signed-in clinician. It gives the same answer for patients who do not exist, so it does not reveal who is in the system.
  - Tests: `tests/test_api.py` ("each clinician sees only their own patients", "another clinician's patient is refused and logged") and T23, which goes through the dashboard. A patient's page shows only that patient's readings, alerts and thresholds.
- [x] **Passwords are stored hashed, never in plain text; keys live in `.env`, not in the repository.**
  - Passwords are hashed with scrypt (n = 2^14, r = 8, p = 1) and a random salt each (`app/security.py`).
  - Session tokens are 256-bit random values. The database stores only their SHA-256 hash, so a stolen copy of the database cannot be used to sign in.
  - The demo password and the device key are in `.env`, which Git ignores. `.env.example` holds placeholders only.
  - In the browser the token is in an httpOnly, SameSite=Strict cookie, so page scripts cannot read it (ADR 6).
- [x] **Traffic between parts is encrypted (HTTPS, MQTT over TLS), or I explain why not in a prototype.** It is not encrypted in the prototype. Every port is bound to `127.0.0.1`, so nothing is reachable from another computer, and no real data travels (A18, A24).
  - **Not built:** a real deployment needs MQTT over TLS on port 8883, with a username and password or a client certificate for each device. It also needs HTTPS in front of the dashboard, which marks the cookie Secure automatically. The link from the dashboard to the API would use TLS, or a private network.
- [x] **Is there a log of who viewed or changed what?** Yes.
  - The `access_log` table records every sign-in, refused sign-in, patient list, patient view, threshold change and acknowledgement, with whether it was allowed. In one preview session it held 19 entries, including one refused view of another clinician's patient.
  - Threshold changes also keep the values before and after (`threshold_changes`).
  - Acknowledgements record who and when.
- [x] **Where could someone attack the system: the feed, the API, the model, the dashboard?** See the threat model below.

### Threat model

STRIDE stands for spoofing, tampering, repudiation, information disclosure, denial of service and elevation of privilege (Shostack, 2014). I went through each part of the system with these six threats.

| Part | Threat (STRIDE) | What could happen | What my design does | Still open |
|---|---|---|---|---|
| Wearable to broker (MQTT) | Spoofing, tampering | A fake device publishes calm readings for a deteriorating patient, or impossible ones to cause alarms | Impossible values are rejected; duplicates are stored once; the API, not the device, decides the status | The broker accepts anonymous clients without TLS (A18). Needs per-device credentials, TLS, and topic rules so a device can publish only to its own patient's topic |
| Wearable to broker | Denial of service | A flood of messages slows the API | Measured capacity is about 50 readings a second against the 20 the pilot needs (ADR 4) | No rate limit for each device |
| `POST /readings` | Spoofing | Anyone posts readings | Needs the device key, compared in constant time; the dashboard's server does not forward this route | One shared key for all devices; real devices would each have their own |
| API sign-in | Spoofing (guessing passwords) | Someone tries many passwords | scrypt makes each guess slow; a wrong password and an unknown email get the same answer; refused sign-ins are logged | No lockout or rate limit. Real accounts would use the trust's single sign-on with multi-factor authentication (A20) |
| API patient routes | Information disclosure, elevation of privilege | A clinician changes the ID in the address to see another clinician's patient | 403 on every route, whether or not the patient exists; every attempt logged | None found in testing |
| Dashboard | Information disclosure | Injected script steals the session | Token in an httpOnly cookie that scripts cannot read; React escapes all text; no third-party scripts | No Content Security Policy header yet |
| Dashboard | Tampering (cross-site request forgery) | Another website makes the browser acknowledge an alert or change thresholds | SameSite=Strict cookie; requests whose `Origin` is another site get 403; only an allowed list of routes is forwarded | — |
| Model | Tampering | Someone swaps `vitals_model.joblib` for a model that never says Critical | The model file is in the repository and the container image, not uploaded at run time; NEWS2 red flags still make a single severe vital Critical whatever the model says | Loading a joblib file runs code, so only trusted files may be loaded; a real system would check a signature or hash |
| Model | Silent failure (drift) | Real patients differ from the simulated training cohort, and recall falls | Each reading stores the model's probabilities, so drift can be measured later | No drift monitoring yet (A17) |
| Database | Information disclosure | The database file is copied | It holds only pseudonymous simulated data and hashed tokens and passwords; in Docker it lives on a volume, not in the image | Not encrypted at rest |
| Alerts | Repudiation | "Nobody told me" | Every alert records when it was raised, escalated, acknowledged (by whom) and resolved | — |

## Safety and fairness
- [x] **Missed Critical (no alert) versus false alarm (alarm fatigue): which does my design favour, and why?** It favours catching Critical readings, but within a limit.
  - The model answers Critical from 20% certainty instead of 50% (A16), and NEWS2-style red flags make any single severe vital Critical at once.
  - Result on unseen patients: recall for Critical 0.904, with 0.07 false alarms per 100 Normal readings (`docs/results/model_comparison.md`).
  - Alarm fatigue is limited by raising one alert per episode, not one per reading, and resolving it only after three Normal readings. Replayed as alerts, the final decision caught all 52 true Critical episodes.
- [x] **Does the model work as well for every risk group, and for patients with and without diabetes?** Not quite. Recall for Critical is:

  | Group | Recall for Critical |
  |---|---|
  | High risk | 0.955 |
  | Medium risk | 0.905 |
  | Low risk | 0.866 |
  | With diabetes | 0.896 |
  | Without diabetes | 0.907 |

  Low-risk patients are below the 0.90 target. Their deteriorations are rarer and milder in the simulation, so the model sees fewer examples. Before any real use I would set the threshold for each group, or collect more low-risk examples.
- [x] **Sensors are less accurate for some patients.** Pulse oximeters overestimate SpO2 in patients with darker skin (Sjoding et al., 2020), so a real hypoxaemia could read as normal. My simulator does not model this, so my results cannot show it. A real deployment would need to validate its devices across skin tones, and the per-patient thresholds should not be relied on to hide the bias.
- [x] **Does the clinician see how sure the model is, and why it raised an alert? The clinician, not the model, decides.** Yes.
  - For each reading the dashboard shows whether the model or a red flag decided, the model's probability for each class, what the threshold rule alone would say, and which vitals scored points and in which direction. The reading history shows the chance of Critical for every reading.
  - Alerts list the failing vitals and say "model 87%" or "red flag".
  - The system never treats a patient: it alerts, and a clinician acknowledges and decides.
- [x] **Does my report say clearly that this is a prototype, not a medical device?** Yes: the README, the login screen ("Prototype. Simulated data only") and assumption A13. Software that informs clinical decisions would be a medical device under the UK Medical Devices Regulations 2002. It would need clinical safety work under DCB0129 and DCB0160 before any use with patients.

## Sustainability and society
- [x] **Roughly how much computing do training and running my system use? Could the edge, a smaller model or less frequent retraining do the job (Weeks 6 and 7)?**
  - The chosen model is small: 318 KB, 0.8 s to train on a laptop, and 2.7 ms per reading (`docs/results/model_comparison.md`, "Size and speed"). The random forest I first tried was 30 times larger (9.8 MB) and 10 times slower, so the choice also cut computing.
  - The whole backend runs on one laptop at about 50 readings a second, and retraining takes seconds, so monthly retraining costs almost nothing.
  - The biggest cost is data:
    - storage: about 9.4 GB a year at the real rate, cut by the retention rule above;
    - the radio on each wearable: one small reading a minute, not a continuous stream.
  - The edge rule on each device means a network outage does not need a server to keep warning (ADR 4).
- [x] **Who could be left out: patients without a smartphone, good signal or digital skills?** The design assumes each patient's device can reach the network.
  - The edge buffer handles short outages, and the dashboard shows Delayed or Offline instead of a false "all clear". A patient in an area with poor signal would still often be Offline, and the system cannot see them then.
  - A real service would need devices with their own mobile connection (no smartphone needed), a phone call when a feed is offline for a long time, and a non-digital route for patients who cannot or will not use a wearable.
  - Patients would also need to give informed consent and be able to stop at any time.
- [ ] **Have I declared where and how I used AI tools?** To be written by the student in the README's "Use of AI tools" section, following the university's rules.

## References for this section
- *Data Protection Act 2018*, c. 12. London: The Stationery Office.
- *UK General Data Protection Regulation* (Regulation (EU) 2016/679 as retained in UK law by the European Union (Withdrawal) Act 2018).
- Shostack, A. (2014) *Threat modeling: designing for security*. Indianapolis, IN: Wiley.
- Sjoding, M.W., Dickson, R.P., Iwashyna, T.J., Gay, S.E. and Valley, T.S. (2020) 'Racial bias in pulse oximetry measurement', *New England Journal of Medicine*, 383(25), pp. 2477–2478.

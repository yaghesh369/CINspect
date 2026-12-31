# CIN and LLPIN format reference

This document describes the format rules used by CINspect. A format-valid number does not establish that a company or LLP exists.

## CIN

A CIN contains 21 characters in six segments:

| Position | Length | Meaning |
| --- | ---: | --- |
| 1 | 1 | Listing status: `L` (listed) or `U` (unlisted) |
| 2-6 | 5 | Industry code |
| 7-8 | 2 | State / Registrar of Companies code |
| 9-12 | 4 | Incorporation year |
| 13-15 | 3 | Company type |
| 16-21 | 6 | Registration number |

Years must be between 1850 and the current year in Asia/Kolkata. `L` with type `PTC` or `OPC` is a warning, not a format error. Do not infer public/private status for `GOI`, `SGC`, or `NPL`.

### State / RoC codes

The code list below was supplied for verification. The final three columns are intentionally blank for the user to complete. Unclear state labels are also left blank rather than guessed.

| Code | State / union territory | Example CIN | Source | Verified |
| --- | --- | --- | --- | --- |
| AN | Andaman and Nicobar Islands |  |  |  |
| AP | Andhra Pradesh |  |  |  |
| AR | Arunachal Pradesh |  |  |  |
| AS | Assam |  |  |  |
| BR | Bihar |  |  |  |
| CH | Chandigarh |  |  |  |
| CT | Chhattisgarh |  |  |  |
| DL | Delhi |  |  |  |
| DN | Dadra and Nagar Haveli |  |  |  |
| DD | Daman and Diu |  |  |  |
| GA | Goa |  |  |  |
| GJ | Gujarat |  |  |  |
| HP | Himachal Pradesh |  |  |  |
| HR | Haryana |  |  |  |
| JH | Jharkhand |  |  |  |
| JK | Jammu and Kashmir |  |  |  |
| KA | Karnataka |  |  |  |
| KL | Kerala |  |  |  |
| LH | Ladakh |  |  |  |
| MH | Maharashtra |  |  |  |
| ML | Meghalaya |  |  |  |
| MN | Manipur |  |  |  |
| MP | Madhya Pradesh |  |  |  |
| MZ | Mizoram |  |  |  |
| NL | Nagaland |  |  |  |
| OD | Odisha |  |  |  |
| OR | Odisha |  |  |  |
| PB | Punjab |  |  |  |
| PY | Puducherry |  |  |  |
| RJ | Rajasthan |  |  |  |
| SK | Sikkim |  |  |  |
| TG | Telangana |  |  |  |
| TS | Telangana |  |  |  |
| TN | Tamil Nadu |  |  |  |
| TR | Tripura |  |  |  |
| UP | Uttar Pradesh |  |  |  |
| UR | Uttarakhand |  |  |  |
| UT | Uttarakhand |  |  |  |
| WB | West Bengal |  |  |  |
| PN | Maharashtra (RoC Pune) |  |  |  |
| TZ | Tamil Nadu (RoC Coimbatore) |  |  |  |
| DC | Delhi (RoC Delhi-II) |  |  |  |
| MR | Maharashtra (RoC Mumbai-II) |  |  |  |
| ME | Maharashtra (RoC Nagpur) |  |  |  |
| UW | Uttar Pradesh (RoC Uttar Pradesh-II) |  |  |  |
| WR | West Bengal (RoC Kolkata-II) |  |  |  |

## Company types

| Code | Meaning |
| --- | --- |
| PLC | Public |
| PTC | Private |
| OPC | One-person |
| GOI | Union government |
| SGC | State government |
| NPL | Not-for-profit (Section 8) |
| FTC | Subsidiary of a foreign company |
| FLC | Public financial lease |
| ULL | Public unlimited |
| ULT | Private unlimited |
| GAP | General association public |
| GAT | General association private |

## LLPIN

LLPIN format: three uppercase letters, a hyphen, and four digits (`AAA-1234`). It does not encode a state, year, or listing status.

## Input cleanup and diagnostics

- Each line is trimmed and uppercased before checking. These two changes alone do not produce a warning.
- Internal spaces, tabs, non-breaking spaces, and zero-width spaces are removed. For an LLPIN, an en dash or em dash becomes a hyphen, and a missing hyphen is inserted for a three-letter/four-digit value. Hyphens are removed from a CIN only when the result is exactly 21 characters. Any such cleanup produces a `TIDIED` warning, and the raw line is retained in `original`.
- If a line contains multiple separate recognized identifiers, it receives `MULTIPLE_IDENTIFIERS`; identifiers are not merged. Later repeated identifiers receive a `DUPLICATE` warning.
- Error positions are 1-based and inclusive, relative to the cleaned value. Line-level issues without a character span use null positions.
- A whole cleaned line matching `^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$` is flagged as `LOOKS_LIKE_GSTIN`; a line matching `^[A-Z]{5}[0-9]{4}[A-Z]$` is flagged as `LOOKS_LIKE_PAN`. These are shape checks only: no GSTIN checksum validation or claim that either identifier is real is made.
- `O`/`0` and `I`/`1` are never substituted. When those letters occur in a numeric CIN segment, the decoder may suggest a possible intended digit.

## References for deployment setup

- [Tailwind CSS: Installing with Vite](https://tailwindcss.com/docs/installation)
- [Vercel: Vite](https://vercel.com/docs/frameworks/frontend/vite)
- [Render: Deploy a Django app](https://render.com/docs/deploy-django)
- [Neon: Connection pooling](https://neon.com/docs/connect/connection-pooling)

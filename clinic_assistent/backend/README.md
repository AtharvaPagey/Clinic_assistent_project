# Backend Refactor README

## Overview

This backend has been refactored into a modular FastAPI structure.

It now separates:

- core infrastructure
- authentication dependencies
- request/response models
- route handlers
- ML pipeline integration

Doctor-side MVP is implemented.  
Next work is mainly patient-side APIs.

---

# Folder Structure

backend/
├── core/
│   ├── auth_utils.py
│   ├── database.py
│   └── __init__.py
│
├── dependencies/
│   ├── auth.py
│   └── __init__.py
│
├── models/
│   ├── auth.py
│   ├── doctor.py
│   ├── result.py
│   └── __init__.py
│
├── routers/
│   ├── auth.py
│   ├── doctors.py
│   └── patients.py
│
├── scripts/
│   ├── test_db.py
│   └── verify_bcrypt.py
│
├── main.py
├── main_pipeline.py
├── models.py              # legacy file (remove later)
└── requirements.txt

---

# Core Layer

## core/database.py

Responsible for MongoDB connection.

Main helper:

```python
get_collection(name)
```

## core/auth_utils.py

has
get_password_hash(password)
verify_password(plain_password, hashed_password)
create_access_token(payload)
used for login/signup

## Dependencies Layer
dependencies/auth.py

Contains route protection dependencies.

Functions:
```python
get_current_doctor()
get_current_patient()
```
These functions:

Read JWT from Authorization header
Decode token
Verify role
Fetch user from database
Return current user

Usage:
```python
Depends(get_current_doctor)
Depends(get_current_patient)
```

# Main App Files

## main.py

FastAPI entrypoint.

Responsibilities:

create app
add CORS
include routers

Keep this file clean.

## main_pipeline.py

Existing ML integration layer.

Used for:

symptom prediction
report OCR + extraction
disease ranking

This file was intentionally left unchanged.

# Models Layer

Pydantic schemas for request/response validation.

## models/auth.py

Contains:
```python
SignupRequest
LoginRequest
Token
TokenData
PredictionRequest
```

Example SignupRequest
```json
{
  "email": "user@mail.com",
  "password": "secret",
  "full_name": "John Doe",
  "role": "doctor"
}
```

Role values:

doctor
patient

## models/doctor.py

Contains:
```python
DoctorResponse
DoctorListResponse
```

Used when returning doctor data.

## models/result.py

Schema for stored results.

Current fields:
```
doctor_id
patient_id
symptoms
findings
diseases
status
created_at
```

# Routers Layer

## routers/auth.py

Mounted routes:

POST /api/auth/signup
POST /api/auth/login

Shared for doctors and patients.

## routers/doctors.py

Mounted under:

/api/doctor

## Implemented Routes

### Get doctor results
GET /api/doctor/results?page=1&limit=10

Returns only results where:
doctor_id == logged_in_doctor.id
Paginated.

### Delete completed result
DELETE /api/doctor/results/{result_id}
Deletes only if owned by current doctor.

## routers/patients.py

Mounted under:

/api/patient

## Implemented Route

## Browse doctors
GET /api/patient/doctors?page=1&limit=10
Requires patient login.
Returns paginated doctor list

# MongoDB Collections

## doctors
Stores doctor accounts.
Example:
```json
{
  "_id": "...",
  "email": "doc@mail.com",
  "full_name": "Dr Smith",
  "hashed_password": "..."
}
```

## patients
Stores patient accounts.
```json
Example:

{
  "_id": "...",
  "email": "patient@mail.com",
  "full_name": "Alice",
  "hashed_password": "..."
}
```

## results
Stores outputs from patient submissions.
Example:
```json
{
  "_id": "...",
  "doctor_id": "...",
  "patient_id": "...",
  "symptoms": ["fever", "cough"],
  "findings": ["Left CP angle blunted"],
  "diseases": {
    "Pneumonia": {
      "score": 0.91
    }
  },
  "status": "pending",
  "created_at": "..."
}
```
# Important Rules

## Convert Mongo _id
Before returning response:
```python
doc["id"] = str(doc["_id"])
del doc["_id"]
```

## Never Return Sensitive Fields
Remove:
```python
hashed_password
```
before sending API response.

## Protect Routes
Use dependencies:
```python
Depends(get_current_doctor)
Depends(get_current_patient)
```

# Legacy File

models.py
Old pre-refactor file.
Can be removed after confirming all imports use models/.
# Setup

## 1) Create a Firebase project

- Create or select a Firebase project in the Firebase Console.
- Enable Firestore in Native mode.
- Enable Firebase Authentication (Email/Password is enough for testing).

## 2) Create a service account key

- In Firebase Console, go to Project Settings -> Service Accounts.
- Generate a new private key and download the JSON file.
- Save it as `firebase_credentials.json` in the project root.

## 3) Configure environment variables

- Update `.env` with your Firebase project ID and credentials file path.
- Ensure `GOOGLE_API_KEY` and `N8N_WEBHOOK_SECRET` are set.

## 4) Deploy Firestore security rules

This project includes [firestore.rules](firestore.rules). Deploy with Firebase CLI:

```bash
firebase login
firebase use --add
firebase deploy --only firestore:rules
```

## 5) Email notifications via Firebase

Install the "Trigger Email" extension in Firebase:

- Extensions -> Trigger Email
- Set the collection name to `mail` (or match `FIREBASE_MAIL_COLLECTION`).
- Configure the sender address and SMTP provider.

The backend queues email documents into the `mail` collection.

## 6) Admin access (custom claims)

To grant admin access across all records, set a custom claim on the user:

```bash
python - <<'PY'
import firebase_admin
from firebase_admin import auth, credentials

cred = credentials.Certificate("firebase_credentials.json")
firebase_admin.initialize_app(cred)

uid = "REPLACE_WITH_ADMIN_UID"
auth.set_custom_user_claims(uid, {"admin": True})
print("Admin claim set")
PY
```

## 7) Run the app

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

For authenticated requests, pass a Firebase ID token in the `Authorization` header:
`Authorization: Bearer <ID_TOKEN>`

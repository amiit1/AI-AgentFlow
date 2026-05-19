import { initializeApp, getApps, getApp } from "firebase/app";
import { getAuth } from "firebase/auth";
import { getFirestore } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyDtXXirkqWofTubrosYRqs_nD4h1nOjzkI",
  authDomain: "kpa-connect.firebaseapp.com",
  projectId: "kpa-connect",
  storageBucket: "kpa-connect.firebasestorage.app",
  messagingSenderId: "1030027595238",
  appId: "1:1030027595238:web:12585c4982ec894a311a27"
};

const app = getApps().length > 0 ? getApp() : initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const db = getFirestore(app);

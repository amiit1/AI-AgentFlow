# **App Name**: MediFlow AI

## Core Features:

- Secure User Authentication: Responsive Login/Registration component utilizing Firebase `createUserWithEmailAndPassword` and `signInWithEmailAndPassword`, and retrieving the JWT using `user.getIdToken()`.
- Global Authentication State Management: An `AuthContext` stores the Firebase ID token and `uid`, making the `Bearer` token reactively available for all protected API requests.
- LangGraph AI Chat Interface: A scrollable chat window where user input and AI responses are displayed. It generates a persistent `uuidv4` as `session_id`, maintains a `message_log` for conversational context (used by the AI tool), and `POST`s messages to the LangGraph backend API with Firebase ID token for security, displaying a loading skeleton during server latency.
- Firestore Appointments Dashboard: Displays a clean, sortable table of patient appointments fetched from a Firestore collection, including formatted `slot_start`, `patient_name`, `symptoms`, `severity` (with color-coded badges), and `status`.
- Firestore Security Rule Validation Tool: Captures and displays Firebase's 'Missing or insufficient permissions' error as a localized UI alert, crucial for validating that Firestore Security Rules correctly isolate data by `patient_id`.
- Dashboard Manual Data Refresh: A dedicated button allows users to manually re-fetch appointment data without requiring a full page reload, ensuring up-to-date information.

## Style Guidelines:

- Color Palette based on professional, calm, and reliable concepts. Light color scheme chosen for optimal readability in a clinical setting.
- Primary color: Muted Professional Blue (#2962FF). Chosen for its calming, trustworthy, and sophisticated attributes, offering good contrast on a light background.
- Background color: Light Blue-Grey (#EDF3F7). A very light, desaturated blue providing a clean and non-distracting canvas.
- Accent color: Dark Muted Teal (#2E4D4D). Analogous to the primary blue, offering a subtle yet distinct contrast for interactive elements or status indicators.
- Headline and Body font: 'Inter' (sans-serif). Chosen for its clean, modern, and objective appearance, ensuring excellent readability for all text content, from chat messages to dashboard entries.
- Use a set of clear, concise, and modern line-art icons that complement the clean UI, maintaining consistency across authentication, chat, and dashboard components.
- Modular and responsive layout with a clean structure. Utilizes card-based elements for the dashboard, distinct chat bubbles, and organized forms, optimized for various screen sizes.
- Implement subtle animations like fade-ins for content loading and gentle slides for navigation transitions, enhancing user experience without being distracting. Use spin indicators for ongoing background processes.
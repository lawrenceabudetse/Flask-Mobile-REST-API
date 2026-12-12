# Flask Mobile REST API (JWT Auth + CRUD)

A lightweight, production-ready REST API built with Python, Flask, SQLAlchemy, and JWT authentication—designed for **Flutter**, **React Native**, and web frontends.

**Live Demo Base URL:** `https://flask-mobile-rest-api.onrender.com`

## Features
- **JWT Authentication:** User signup, login, profile lookup, and 30-day silent refresh tokens.
- **Password Security:** Salted password hashing via `werkzeug.security`.
- **User-Scoped CRUD:** Create, read, update, and delete items isolated per authenticated user.
- **Mobile-Ready Queries:** Built-in pagination (`?page=1&limit=10`) and search (`?q=keyword`).

## API Endpoints

| Method | Endpoint | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | No | Server health check |
| `POST` | `/api/auth/signup` | No | Register a new user & return tokens |
| `POST` | `/api/auth/login` | No | Authenticate user & return tokens |
| `POST` | `/api/auth/refresh` | Refresh Token | Issue a new access token |
| `GET` | `/api/auth/me` | Access Token | Get current user profile |
| `POST` | `/api/items` | Access Token | Create a new item |
| `GET` | `/api/items` | Access Token | List user items (supports `page`, `limit`, `q`) |
| `PUT` | `/api/items/<id>` | Access Token | Update an existing item |
| `DELETE` | `/api/items/<id>` | Access Token | Delete an item |

## Need a Custom Backend for Your App?
Available for custom Flask REST APIs, database modeling, and cloud deployment for Flutter & React Native projects.

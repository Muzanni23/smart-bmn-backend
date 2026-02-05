# Panduan Deployment Smart BMN (Microservices)

Sistem kini terbagi menjadi 2 service utama (karena Frontend belum di-build):
1.  **Backend** (Port 5000)
2.  **ML Service** (Port 5001)

## Cara Deploy dengan Docker Compose

1.  **Upload** seluruh folder project ke server.
2.  **Jalankan**:
    ```bash
    docker compose up -d --build
    ```

3.  **Cek Status**:
    ```bash
    docker compose ps
    ```
    Anda harus melihat 2 container berjalan: `smart_bmn_backend` dan `smart_bmn_ml`.

## Konfigurasi Cloudflare Tunnel

Karena sekarang ada 2 service, Anda perlu mengatur Tunnel Anda agar mengarah ke **Backend** (`smart_bmn_backend:5000`).

*   Arahkan domain `app.techsmartapps.com` ke `http://smart_bmn_backend:5000` (jika menggunakan network docker) atau `http://localhost:5000`.

## Catatan Frontend
Folder `/frontend` saat ini hanya berisi panduan setup. Jika nanti Anda install Node.js dan build frontend-nya, Anda bisa menambahkan service baru di `docker-compose.yml` untuk frontend tersebut.

# Shadow Dodge — Turn-Based Boss Battle (Pygame)

Game turn-based sederhana menggunakan **Pygame** dengan mekanisme **menghindar (dodge)** dan **serangan kombo tombol acak**, lengkap dengan konfigurasi berbasis **JSON** untuk bos, tingkat kesulitan, pengaturan umum, gambar/placeholder, musik (BGM), dan efek suara (SFX).

## Cara Menjalankan

Pastikan Python 3 dan `pygame` sudah terpasang:

```bash
pip install -r requirements.txt
python main.py
```

## Kontrol Permainan

- **Menu Utama & Pengaturan**
  - **Panah Atas / Bawah**: Pilih menu (`Mulai Game`, `Pilih Bos`, `Kesulitan`, `Pengaturan`, `Keluar`)
  - **Panah Kiri / Kanan**: Ubah isi pilihan (ganti Bos, Kesulitan, atau Volume Audio Aktif/Mati)
  - **Enter / Spasi / Klik**: Konfirmasi pilihan
  - **Reload JSON** & pengaturan **Volume Audio** tersedia di dalam menu **Pengaturan**
- **Fase Bertahan (Giliran Bos)**
  - Karakter mulai di tengah, lalu saat memilih arah (**Panah Atas / Bawah / Kiri / Kanan**) karakter akan **tetap diam di lokasi terakhir**
  - Menghindar ke arah berlawanan dari serangan bos menghasilkan **PERFECT DODGE!**
- **Fase Menyerang (Giliran Pemain)**
  - Tekan urutan kombinasi tombol acak (`Atas`, `Bawah`, `Kiri`, `Kanan`, `Spasi` — boleh berulang) sebelum waktu habis untuk mengurangi **1 Turn HP** bos
  - Jika salah tombol di pertengahan kombo, kombo **kembali ke awal**
  - Pada mode **Hard**, salah kombo juga menyebabkan pemain **kena serang sendiri (-1 HP)**
- **Lainnya**
  - **ESC**: Buka / tutup menu jeda (atau kembali dari Pengaturan)

## Pengaturan Berbasis JSON

Semua konfigurasi utama ada di folder `data/`:

1. **`data/bosses.json`** — Tambah/edit bos:
   - `hp_turns`: darah bos (berapa turn serangan sukses sampai mati)
   - `attack_speed`, `telegraph_duration`, `attack_duration`, `cooldown_duration`: kecepatan aba-aba & serangan
   - `size`, `color`, `telegraph_color`, `attack_color`: ukuran & warna blok placeholder
   - `image`: path gambar opsional (kosongkan `""` untuk pakai blok placeholder)
   - `bgm`: path musik khusus bos opsional
2. **`data/difficulties.json`** — Atur tingkat kesulitan:
   - `easy`: `enemy_attack_count: 3`, `player_combo_length: 3`
   - `medium`: `enemy_attack_count: 5`, `player_combo_length: 5`
   - `hard`: `enemy_attack_count: 8`, `player_combo_length: 8`
   - `attack_speed_multiplier`, `combo_time_per_key`, `player_hp_bonus`
3. **`data/settings.json`** — Atur ukuran layar, HP pemain, posisi gerak, aturan dodge (`dodge_rule`: `"avoid"` atau `"opposite"`), penalti salah tombol kombo, volume audio, dan warna tema.
4. **`data/audio.json`** — Isi path musik (`bgm`) dan efek suara (`sfx`). Jika dibiarkan kosong `""` atau file belum ada, game tetap berjalan normal tanpa error.

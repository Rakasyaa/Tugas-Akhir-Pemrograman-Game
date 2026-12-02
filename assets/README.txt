PANDUAN ASSET (GAMBAR, MUSIK, & SFX)
=====================================

1. GAMBAR (Sprites)
   Taruh gambar (.png / .jpg) di folder:
   - assets/images/

   Lalu isi path-nya di JSON:
   - Karakter pemain: data/settings.json -> "player" -> "image": "assets/images/player.png"
   - Bos:             data/bosses.json   -> "image": "assets/images/slime.png"
   Jika dikosongkan ("") atau file tidak ditemukan, game otomatis menampilkan blok placeholder.

2. MUSIK LATAR (BGM)
   Taruh file musik (.ogg / .mp3 / .wav) di folder:
   - assets/audio/bgm/

   Lalu isi path-nya di data/audio.json pada bagian "bgm" (menu, battle, victory, gameover)
   atau khusus per bos di data/bosses.json pada field "bgm".
   Jika dikosongkan (""), musik tidak diputar (aman, tidak error).

3. EFEK SUARA (SFX)
   Taruh file efek suara (.wav / .ogg) di folder:
   - assets/audio/sfx/

   Lalu isi path-nya di data/audio.json pada bagian "sfx".
   Jika dikosongkan (""), SFX dilewati secara otomatis tanpa error.

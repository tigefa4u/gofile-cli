"""Pesan bahasa Indonesia.

Kunci harus sama satu-per-satu dengan ``locales/en.py``, termasuk
``{placeholder}``; tes memeriksa itu. Nilai adalah template ``str.format``.
"""

MESSAGES: dict[str, str] = {
    # ---------------- alias ----------------
    "alias.acc": "Alias untuk 'account'.",
    "alias.contents.cp": "Alias untuk 'copy'.",
    "alias.contents.ls": "Alias untuk 'get'.",
    "alias.contents.mv": "Alias untuk 'move'.",
    "alias.contents.rm": "Alias untuk 'delete'.",
    "alias.directlinks.rm": "Alias untuk 'delete'.",
    "alias.dl": "Alias untuk 'directlinks'.",
    "alias.ls": "Alias untuk 'contents get'.",
    "alias.me": "Alias untuk 'whoami'.",
    "alias.mkdir": "Alias untuk 'contents create-folder'.",
    "alias.rm": "Alias untuk 'contents delete'.",
    "alias.up": "Alias untuk 'upload'.",
    # ---------------- tingkat atas ----------------
    "app.about": ("Kelola file dan folder di [blue]Gofile[/blue] dari command line."),
    "group.account.about": "Kelola akun Gofile.",
    "group.contents.about": "Kelola file dan folder.",
    "group.directlinks.about": "Kelola tautan langsung (Premium).",
    # ---------------- argumen ----------------
    "arg.account.account_id": "UUID akun.",
    "arg.account.show.account_id": "UUID akun. Kosongkan untuk mencari dari token.",
    "arg.contents.content_id": "UUID folder/file atau kode berbagi.",
    "arg.contents.content_uuid": "UUID konten.",
    "arg.contents.copy_ids": "UUID konten yang akan disalin.",
    "arg.contents.delete_ids": "UUID konten yang akan dihapus.",
    "arg.contents.import_ids": "UUID konten yang akan diimpor.",
    "arg.contents.move_ids": "UUID konten yang akan dipindahkan.",
    "arg.contents.parent_folder_id": (
        "UUID folder induk (UUID folder root untuk tingkat teratas)."
    ),
    "arg.contents.search_folder": "UUID folder atau kode berbagi untuk dicari.",
    "arg.contents.searched_string": "Teks yang dicocokkan dengan nama dan tag.",
    "arg.contents.update_content_id": "UUID konten (kode berbagi tidak diterima).",
    "arg.directlinks.id": "UUID tautan langsung.",
    "arg.help.command": "Path command, mis. 'contents get'. Kosongkan untuk CLI.",
    "arg.upload.paths": "File atau folder yang akan diunggah.",
    # ---------------- pesan client ----------------
    "client.not_a_file": "bukan file: {path}",
    "client.not_a_path": "bukan file atau folder: {path}",
    "client.not_json_object": "respons bukan objek JSON",
    "client.timed_out": "request habis waktu",
    "client.unknown_region": "region unggah tidak dikenal {region} (pilih {known})",
    # ---------------- bantuan command ----------------
    "cmd.account.create.help": "Buat akun Gofile (guest bila tanpa email).",
    "cmd.account.getid.help": "Cari tahu akun di balik token saat ini.",
    "cmd.account.reset_token.help": (
        "Batalkan token saat ini dan kirim token baru lewat email (jangan untuk guest)."
    ),
    "cmd.account.show.help": "Tampilkan detail lengkap akun.",
    "cmd.contents.copy.help": "Salin file/folder ke folder tujuan (Premium).",
    "cmd.contents.create_folder.help": "Buat folder di dalam folder induk.",
    "cmd.contents.delete.help": ("Hapus file dan/atau folder (rekursif untuk folder)."),
    "cmd.contents.get.help": (
        "Baca folder (metadata + isinya) atau metadata satu file (Premium)."
    ),
    "cmd.contents.import.help": ("Impor konten yang dibagikan ke akun Anda (Premium)."),
    "cmd.contents.move.help": "Pindahkan file/folder ke folder lain (Premium).",
    "cmd.contents.search.help": (
        "Cari isi folder secara rekursif berdasarkan nama atau tag (Premium)."
    ),
    "cmd.contents.update.help": (
        "Perbarui satu atau lebih atribut file atau folder (satu panggilan API"
        " per atribut)."
    ),
    "cmd.directlinks.create.help": (
        "Buat tautan langsung (Premium).\n\n"
        "Satu konten maksimal punya 100 tautan langsung, masing-masing dengan"
        " batasannya sendiri."
    ),
    "cmd.directlinks.delete.help": "Hapus tautan langsung (Premium).",
    "cmd.directlinks.update.help": (
        "Perbarui tautan langsung (Premium). Field yang dikosongkan tetap seperti"
        " semula."
    ),
    "cmd.help.help": "Tampilkan bantuan CLI atau untuk sebuah path command.",
    "cmd.upload.help": "Unggah satu atau lebih file atau folder ke Gofile.",
    "cmd.whoami.help": "Tampilkan detail lengkap akun saat ini.",
    # ---------------- galat dan peringatan ----------------
    "err.guest_with_token": "Kesalahan: --guest tidak bisa dipakai bersama token.",
    "err.no_attribute": "Kesalahan: tidak ada atribut yang diberikan.",
    "err.no_files": "Kesalahan: tidak ada file untuk diunggah.",
    "err.no_files_in_folder": "Kesalahan: tidak ada file di folder: {path}",
    "err.no_such_command": "Kesalahan: Command tidak dikenal {name}.",
    "err.no_token": (
        "Kesalahan: token API belum ada. Set --token, atau $GOFILE_API_TOKEN"
        " (fnox exec --only GOFILE_API_TOKEN -- ...)."
    ),
    "err.no_token_guest": (
        "Kesalahan: token API belum ada. Set --token, atau $GOFILE_API_TOKEN"
        " (fnox exec --only GOFILE_API_TOKEN -- ...), atau pakai --guest."
    ),
    "err.path_missing": "Kesalahan: path tidak ada: {path}",
    "err.prefix": "Kesalahan: {message}",
    "err.refuse_guest_reset": (
        "Menolak: mereset token akun guest membuat akun tidak bisa dipulihkan"
        " (alamatnya tidak menerima email)."
    ),
    "err.refuse_reset": (
        "Menolak tanpa --yes: ini membatalkan token saat ini seketika."
    ),
    "err.refuse_yes": "Menolak tanpa --yes.",
    "err.resolve_account_id": "Kesalahan: tidak bisa menemukan id akun.",
    "err.unknown_language": (
        "Kesalahan: bahasa tidak dikenal '{lang}' (pilih {languages})."
    ),
    "err.upload_batch_partial": (
        "Kesalahan: {error} setelah {done} dari {total} file;"
    ),
    # ---------------- petunjuk status galat ----------------
    "hint.error-accountId": "id akun tidak cocok dengan akun milik token",
    "hint.error-field": "ada parameter yang gagal validasi",
    "hint.error-limits": "kuota akun terlampaui (penyimpanan atau jumlah konten)",
    "hint.error-notFound": (
        "konten tidak dikenal, atau konten di recycle bin yang bukan milik Anda"
    ),
    "hint.error-notOwner": "konten milik akun lain",
    "hint.error-notPremium": "endpoint ini butuh akun Premium",
    "hint.error-owner": "konten milik akun lain",
    "hint.error-premiumRequired": "ini butuh akun Premium",
    "hint.error-protectedFolder": "folder root dan recycle bin dilindungi",
    "hint.error-rootFolder": "folder root tidak bisa diubah dengan cara ini",
    "hint.error-token": "token tidak ada, atau token ditolak",
    "hint.error-wrongToken": "token ditolak",
    "hint.rate_limit": "batas laju terlampaui; mundur lalu coba lagi",
    "hint.rate_limit_wait": (
        "batas laju terlampaui; mundur lalu coba lagi setelah {seconds}s"
    ),
    "help.did_you_mean": " Mungkin maksud Anda {matches}?",
    # ---------------- opsi ----------------
    "opt.account.email": (
        "Email untuk akun standar yang bisa dipulihkan. Kosongkan untuk akun guest."
    ),
    "opt.account.reset_yes": "Konfirmasi reset token.",
    "opt.contents.delete_after_expiry": (
        "Premium: hapus permanen saat kedaluwarsa. Butuh --expiry."
    ),
    "opt.contents.description": (
        "Deskripsi folder (markdown, maks 2000). Kosong menghapusnya."
    ),
    "opt.contents.expiry": "Timestamp Unix kedaluwarsa; 0 menghapusnya.",
    "opt.contents.filter": (
        "Filter substring tanpa membedakan huruf besar/kecil pada nama/tag anak."
    ),
    "opt.contents.folder_name": (
        "Nama tampilan folder. Kosongkan untuk dibuat otomatis."
    ),
    "opt.contents.from": ("Hanya konten yang dibuat pada/setelah timestamp Unix ini."),
    "opt.contents.maxdepth": "Kedalaman anak bersarang 1-16 (bawaan 1).",
    "opt.contents.mod_time": "Timestamp Unix waktu modifikasi.",
    "opt.contents.new_name": "Nama konten baru (maks 255).",
    "opt.contents.page": "Nomor halaman (mulai 1).",
    "opt.contents.page_size": "Jumlah item per halaman.",
    "opt.contents.password": (
        "Kata sandi folder, plaintext (di-hash SHA-256 sebelum dikirim)."
    ),
    "opt.contents.public_create": (
        "Bisa dibagikan lewat tautan. Kosongkan untuk mengikuti folder induk."
    ),
    "opt.contents.public_update": "Jadikan folder publik/privat.",
    "opt.contents.sort_direction": (
        "1 menaik, -1 menurun (bawaan API bila dikosongkan: -1)."
    ),
    "opt.contents.sort_field": "createTime|name|size|downloads|mimetype.",
    "opt.contents.tags": "Tag dipisah koma. Kosong menghapus semua.",
    "opt.contents.to": ("Hanya konten yang dibuat pada/sebelum timestamp Unix ini."),
    "opt.contents.update_password": (
        "Kata sandi 4-100 karakter, plaintext (di-hash SHA-256); kosong menghapusnya."
    ),
    "opt.destination": "UUID folder tujuan.",
    "opt.directlinks.auth": "HTTP basic auth 'user:pass' (bisa diulang).",
    "opt.directlinks.auth_update": ("Pasangan 'user:pass' pengganti (bisa diulang)."),
    "opt.directlinks.clear_auth": "Hapus auth.",
    "opt.directlinks.clear_domains_allowed": "Hapus domain yang diizinkan.",
    "opt.directlinks.clear_domains_blocked": "Hapus domain yang diblokir.",
    "opt.directlinks.clear_ips": "Hapus daftar putih IP.",
    "opt.directlinks.domain_allowed": ("Domain perujuk yang diizinkan (bisa diulang)."),
    "opt.directlinks.domain_allowed_update": (
        "Domain yang diizinkan pengganti (bisa diulang)."
    ),
    "opt.directlinks.domain_blocked": ("Domain perujuk yang diblokir (bisa diulang)."),
    "opt.directlinks.domain_blocked_update": (
        "Domain yang diblokir pengganti (bisa diulang)."
    ),
    "opt.directlinks.expire": (
        "Timestamp Unix kedaluwarsa. Kosongkan agar tidak pernah kedaluwarsa."
    ),
    "opt.directlinks.expire_update": (
        "Timestamp Unix kedaluwarsa baru; 4102444800 = tidak pernah."
    ),
    "opt.directlinks.ip": "IPv4 yang diizinkan (bisa diulang).",
    "opt.directlinks.ip_update": "Daftar putih IPv4 pengganti (bisa diulang).",
    "opt.lang": ("Bahasa keluaran (en, id). Juga $GOFILE_LANG atau locale sistem."),
    "opt.source_password": ("Kata sandi sumber, plaintext (di-hash SHA-256)."),
    "opt.token": "Token akun Gofile. Juga $GOFILE_API_TOKEN atau file .env.",
    "opt.upload.folder_id": (
        "UUID folder tujuan. Kosongkan untuk membuat folder publik baru di root akun."
    ),
    "opt.upload.guest": (
        "Unggah tanpa akun. Menampilkan token guest baru dan memakainya untuk"
        " semua file dalam batch. Ditolak kalau token sudah diset."
    ),
    "opt.upload.recursive": "Unggah juga file di subfolder.",
    "opt.upload.region": ("Region unggah ({choices}). Bawaannya region terdekat."),
    "opt.upload.timeout": "Batas waktu request dalam detik.",
    "opt.version": "Tampilkan versi lalu keluar.",
    "opt.yes_delete": "Konfirmasi penghapusan.",
    # ---------------- keluaran ----------------
    "out.guest_token": ("Token guest (simpan; akun ini tidak punya email):\n{token}"),
    "out.table.download_page": "Halaman unduh",
    "out.table.file": "File",
    "out.table.parent_folder": "Folder induk",
    "out.table.size": "Ukuran",
    "out.table.title": "File terunggah",
    "out.uploading": "Mengunggah ke Gofile",
    "out.uploading_file": "Mengunggah {name}",
    # ---------------- peringatan ----------------
    "warn.delete_after_expiry": (
        "Peringatan: --delete-after-expiry diabaikan tanpa --expiry; API hanya"
        " memakainya bersama nilai kedaluwarsa."
    ),
    "warn.missing_guest_token": (
        "Peringatan: respons unggah tidak berisi guestToken; file berikutnya"
        " bisa masuk ke akun guest lain."
    ),
    "warn.missing_parent_folder": (
        "Peringatan: respons unggah tidak berisi parentFolder; file berikutnya"
        " bisa masuk ke folder lain."
    ),
}

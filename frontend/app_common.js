(function () {
  const AUTH_USER_KEY = "authUser";
  const UNSAFE_HTTP_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
  const nativeFetch = window.fetch.bind(window);
  let csrfToken = null;
  let csrfTokenRequest = null;
  let authStateVersion = 0;
  let authSessionRequest = null;
  let authSessionVerified = false;

  // Light or dark colours. Applied here, before the page styles, so a dark page
  // never flashes white while it loads.
  const THEME_KEY = "careerNavigatorTheme";
  let theme = "light";
  try { theme = localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light"; } catch (error) { /* Storage can be unavailable. */ }
  // The Node tests load this file with a minimal document that has no root element.
  if (document.documentElement) document.documentElement.dataset.theme = theme;

  function getRequestUrl(input) {
    if (typeof input === "string" || input instanceof URL) {
      return new URL(input, window.location.href);
    }
    if (typeof Request !== "undefined" && input instanceof Request) {
      return new URL(input.url, window.location.href);
    }
    return null;
  }

  function isSameOriginRequest(input) {
    const requestUrl = getRequestUrl(input);
    return Boolean(requestUrl && requestUrl.origin === window.location.origin);
  }

  function getRequestMethod(input, options) {
    if (options && options.method) {
      return String(options.method).toUpperCase();
    }
    if (typeof Request !== "undefined" && input instanceof Request) {
      return input.method.toUpperCase();
    }
    return "GET";
  }

  async function loadCsrfToken() {
    if (csrfToken) {
      return csrfToken;
    }
    if (!csrfTokenRequest) {
      csrfTokenRequest = nativeFetch("/auth/csrf-token", {
        credentials: "same-origin",
        cache: "no-store"
      })
        .then(async (response) => {
          const payload = await response.json().catch(() => ({}));
          if (!response.ok || !payload.csrf_token) {
            throw new Error(payload.detail || "Could not establish a secure browser session.");
          }
          csrfToken = payload.csrf_token;
          return csrfToken;
        })
        .finally(() => {
          csrfTokenRequest = null;
        });
    }
    return csrfTokenRequest;
  }

  async function fetchWithCsrfToken(input, options = {}) {
    const token = await loadCsrfToken();
    const inheritedHeaders = typeof Request !== "undefined" && input instanceof Request
      ? input.headers
      : undefined;
    const headers = new Headers(options.headers || inheritedHeaders || {});
    headers.set("X-CSRF-Token", token);
    return nativeFetch(input, { ...options, headers });
  }

  async function secureFetch(input, options = {}) {
    const method = getRequestMethod(input, options);
    if (!UNSAFE_HTTP_METHODS.has(method) || !isSameOriginRequest(input)) {
      return nativeFetch(input, options);
    }

    let response = await fetchWithCsrfToken(input, options);
    if (response.status !== 403) {
      return response;
    }

    const payload = await response.clone().json().catch(() => ({}));
    if (payload.detail !== "CSRF validation failed.") {
      return response;
    }

    // Login and logout rotate the signed session cookie, which also rotates its CSRF token.
    csrfToken = null;
    response = await fetchWithCsrfToken(input, options);
    return response;
  }

  window.fetch = secureFetch;

  function getAuthUser() {
    try {
      const raw = localStorage.getItem(AUTH_USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (error) {
      return null;
    }
  }

  // The latest report this browser keeps. It powers "Your report" and the report page.
  const LATEST_REPORT_KEYS = ["analysisResult", "analysisOwner", "pipelineStatus", "uploadedResumeName", "selectedJobRole", "selectedJobDescription", "analysisStartedAt"];
  const REPORT_PREVIEW_KEYS = ["resumeVisualPreviewDataUrl", "resumeVisualPreviewType", "resumeVisualPreviewName", "resumeVisualPreviewResultKey", "resumeRenderedPreviewDataUrl", "resumeRenderedPreviewName", "resumeRenderedPreviewResultKey"];

  // Forget the latest report: always, or only when it is the given saved report.
  // The page hears "career-navigator-report-cleared" and hides "Your report" and
  // an open report straight away.
  function forgetLatestReport(only) {
    try {
      if (only) {
        const stored = JSON.parse(localStorage.getItem("analysisResult") || "null");
        if (!stored) return false;
        const sameId = Boolean(only.analysisId) && Number(stored.analysis_id) === Number(only.analysisId);
        const sameKey = Boolean(only.historyKey) && getAnalysisHistoryKey(stored, localStorage.getItem("selectedJobRole") || "") === only.historyKey;
        if (!sameId && !sameKey) return false;
      }
      LATEST_REPORT_KEYS.forEach((key) => localStorage.removeItem(key));
      REPORT_PREVIEW_KEYS.forEach((key) => {
        localStorage.removeItem(key);
        sessionStorage.removeItem(key);
      });
    } catch (error) {
      return false;
    }
    window.dispatchEvent(new CustomEvent("career-navigator-report-cleared"));
    return true;
  }

  function hasCurrentUserReport() {
    if (!authSessionVerified) return false;
    try {
      const user = getAuthUser();
      const owner = (localStorage.getItem("analysisOwner") || "").toLowerCase();
      const raw = localStorage.getItem("analysisResult");
      if (!user?.email || !owner || owner !== user.email.toLowerCase() || !raw) return false;
      const result = JSON.parse(raw);
      const rawScore = result?.matching_percentage;
      const validScore = (typeof rawScore === "number" || typeof rawScore === "string")
        && String(rawScore).trim() !== "" && Number.isFinite(Number(rawScore))
        && Number(rawScore) >= 0 && Number(rawScore) <= 100;
      const hasEvidence = result && typeof result === "object" && (
        result.resume_summary || result.compatibility || result.role_recommendation
        || result.feedback || result.analysis_id
      );
      const isFictionalSample = result?.summary === "Sample analysis for demo"
        && result.uploaded_resume_name === "sample_resume.pdf";
      return Boolean(validScore && hasEvidence && !isFictionalSample);
    } catch (error) {
      return false;
    }
  }

  function setAuthUser(user, onChange) {
    authStateVersion += 1;
    if (user) {
      localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(AUTH_USER_KEY);
    }
    if (typeof onChange === "function") {
      onChange();
    }
    window.dispatchEvent(new CustomEvent("career-navigator-auth-changed", {
      detail: { user: user || null }
    }));
  }

  function syncAuthUserFromServer() {
    if (!window.location.protocol.startsWith("http")) {
      return Promise.resolve(getAuthUser());
    }
    if (authSessionRequest) {
      return authSessionRequest;
    }

    const startingVersion = authStateVersion;
    authSessionRequest = nativeFetch("/auth/session", {
      credentials: "same-origin",
      cache: "no-store"
    })
      .then(async (response) => {
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) {
          throw new Error(payload.detail || "Could not validate the current session.");
        }

        // Do not overwrite a login/logout that completed while this GET was in flight.
        if (startingVersion !== authStateVersion) {
          return getAuthUser();
        }
        const user = payload.authenticated && payload.user ? payload.user : null;
        setAuthUser(user);
        authSessionVerified = true;
        return user;
      })
      .catch(() => {
        authSessionVerified = false;
        return getAuthUser();
      })
      .finally(() => {
        authSessionRequest = null;
      });
    return authSessionRequest;
  }

  function getPasswordValidationMessage(password) {
    if (!password || password.length < 8) {
      return "Password must be at least 8 characters.";
    }
    if (!/[A-Za-z]/.test(password)) {
      return "Password must include at least 1 letter.";
    }
    if (!/\d/.test(password)) {
      return "Password must include at least 1 number.";
    }
    if (!/[^A-Za-z0-9]/.test(password)) {
      return "Password must include at least 1 special character, for example !, @, #, or $.";
    }
    return "";
  }

  function isValidEmail(email) {
    return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(email || "").trim().toLowerCase());
  }

  function sanitizePinInput(input, clearMixedText = false) {
    if (!input) {
      return;
    }
    const rawValue = input.value || "";
    if (clearMixedText && /\D/.test(rawValue)) {
      input.value = "";
      return;
    }
    const digitsOnly = rawValue.replace(/\D/g, "").slice(0, 6);
    if (rawValue !== digitsOnly) {
      input.value = digitsOnly;
    }
  }

  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      "\"": "&quot;",
      "'": "&#39;"
    }[character]));
  }

  const LANGUAGE_KEY = "careerNavigatorLanguage";
  const translations = {
    "How it works": "Cara ia berfungsi",
    "Sample results": "Contoh hasil",
    "Your report": "Laporan anda",
    "Admin insights": "Wawasan pentadbir",
    "Home": "Laman utama",
    "Results": "Keputusan",
    "Admin Insights": "Wawasan pentadbir",
    "Resume feedback for your next role": "Maklum balas resume untuk peranan anda seterusnya",
    "Make your next resume": "Jadikan resume anda yang seterusnya",
    "stronger.": "lebih mantap.",
    "See how your resume matches the role you want, discover missing evidence, and get clear advice on what to improve.": "Lihat padanan resume anda dengan peranan pilihan, kenal pasti bukti yang kurang dan dapatkan cadangan penambahbaikan yang jelas.",
    "Check my resume": "Semak resume saya",
    "See a sample report": "Lihat contoh laporan",
    "Your latest report is ready": "Laporan terkini anda sudah tersedia",
    "Return directly to the results you were viewing.": "Kembali terus ke keputusan yang anda lihat tadi.",
    "Continue report": "Teruskan laporan",
    "Role-based matching": "Padanan mengikut peranan",
    "ATS format feedback": "Maklum balas format ATS",
    "Practical improvement tips": "Tip penambahbaikan praktikal",
    "Role match": "Padanan peranan",
    "Practical tips": "Tip praktikal",
    "Three parts of your report. Tap one to see a sample.": "Tiga bahagian laporan anda. Ketik satu untuk melihat contoh.",
    "The same sections your own report shows, with fictional data.": "Bahagian yang sama seperti laporan anda sendiri, dengan data rekaan.",
    "From the built-in sample report": "Daripada contoh laporan terbina dalam",
    "Quick tour": "Lawatan pantas",
    "Quick tour: how to check your resume": "Lawatan pantas: cara menyemak resume anda",
    "Play tour": "Main lawatan",
    "Pause tour": "Jeda lawatan",
    "Back": "Kembali",
    "Next": "Seterusnya",
    "Previous step": "Langkah sebelumnya",
    "Next step": "Langkah seterusnya",
    "Choose a step": "Pilih langkah",
    "Step 3": "Langkah 3",
    "Step 4": "Langkah 4",
    "Step 5": "Langkah 5",
    "Draft": "Draf",
    "Get your ATS resume draft": "Dapatkan draf resume ATS anda",
    "The report builds a clean one-column draft from your own evidence. Review it, then download the PDF.": "Laporan membina draf satu lajur yang kemas daripada bukti anda sendiri. Semak dahulu, kemudian muat turun PDF.",
    "Reading the text in your image, then analyzing it. Images take longer than PDFs, often up to a minute. To change the role or file, choose Stop waiting.": "Membaca teks dalam imej anda, kemudian menganalisisnya. Imej mengambil masa lebih lama daripada PDF, selalunya sehingga seminit. Untuk menukar peranan atau fail, pilih Berhenti menunggu.",
    "Still working. Images, scanned PDFs and the first check after the site has been quiet can take up to a minute. To change the role or file, choose Stop waiting.": "Masih diproses. Imej, PDF imbasan dan semakan pertama selepas laman lama tidak digunakan boleh mengambil masa sehingga seminit. Untuk menukar peranan atau fail, pilih Berhenti menunggu.",
    "Analyzing your resume against the selected role. To change the role or file, choose Stop waiting.": "Menganalisis resume anda berdasarkan peranan yang dipilih. Untuk menukar peranan atau fail, pilih Berhenti menunggu.",
    "Analyzing your resume and looking for a suitable role. To change the role or file, choose Stop waiting.": "Menganalisis resume anda dan mencari peranan yang sesuai. Untuk menukar peranan atau fail, pilih Berhenti menunggu.",
    "Upload": "Muat naik",
    "Upload your resume": "Muat naik resume anda",
    "Drop a PDF, PNG or JPG file. A text-based PDF gives the clearest result.": "Letakkan fail PDF, PNG atau JPG. PDF berasaskan teks memberikan hasil paling jelas.",
    "Reading your resume…": "Membaca resume anda…",
    "Choose your target role": "Pilih peranan sasaran anda",
    "Type a role or pick a popular one. Leave it empty and the navigator suggests the closest match.": "Taip peranan atau pilih peranan popular. Biarkan kosong dan navigator akan mencadangkan padanan paling hampir.",
    "See your score": "Lihat skor anda",
    "Fix the next edits": "Buat suntingan seterusnya",
    "Follow the top three edits, then check again to see your progress.": "Ikut tiga suntingan utama, kemudian semak semula untuk melihat kemajuan anda.",
    "Add missing keywords with real evidence": "Tambah kata kunci yang tiada dengan bukti sebenar",
    "Show the result of each project": "Tunjukkan hasil setiap projek",
    "Use clear section headings": "Gunakan tajuk bahagian yang jelas",
    "since your last check": "sejak semakan lepas anda",
    "UTS CS Readiness Score": "Skor kesediaan UTS CS",
    "Show details": "Tunjuk butiran",
    "Minimize": "Kecilkan",
    "Resume feedback for Computer Science students": "Maklum balas resume untuk pelajar Sains Komputer",
    "Role matching": "Padanan peranan",
    "Improvement tips": "Tip penambahbaikan",
    "ATS resume drafts": "Draf resume ATS",
    "Final Year Project 2026": "Projek Tahun Akhir 2026",
    "University of Technology Sarawak logo": "Logo University of Technology Sarawak",
    "Ready for user action": "Sedia untuk tindakan anda",
    "Generated from analysis": "Dijana daripada analisis",
    "Display": "Paparan",
    "Preferences and security": "Pilihan dan keselamatan",
    "Your preferences": "Pilihan anda",
    "Full sample report": "Laporan contoh penuh",
    "Language": "Bahasa",
    "Appearance": "Tema warna",
    "Light": "Cerah",
    "Dark": "Gelap",
    "Your choice is saved in this browser.": "Pilihan anda disimpan dalam pelayar ini.",
    "Choose the language and colours, and manage your verified email and password.": "Pilih bahasa dan warna, serta urus e-mel yang disahkan dan kata laluan anda.",
    "Choose the language and colours for this site.": "Pilih bahasa dan warna untuk laman ini.",
    "Custom role typed by user.": "Peranan tersuai ditaip oleh pengguna.",
    "The Top 3 list below shows the closest database roles.": "Senarai 3 teratas di bawah menunjukkan peranan pangkalan data terdekat.",
    "Turn your feedback into an": "Jadikan maklum balas anda",
    "ATS-ready draft.": "draf sedia ATS.",
    "After the analysis, the report builds a clean resume draft from your own evidence for the role you chose. You review it, then download it as a PDF.": "Selepas analisis, laporan membina draf resume yang kemas daripada bukti anda sendiri untuk peranan yang anda pilih. Anda semak dahulu, kemudian muat turunnya sebagai PDF.",
    "Built from your resume": "Dibina daripada resume anda",
    "Your name, contact details, skills, projects and education stay in their own sections.": "Nama, butiran hubungan, kemahiran, projek dan pendidikan anda kekal dalam bahagian masing-masing.",
    "A layout ATS can read": "Susun atur yang boleh dibaca ATS",
    "One column and standard headings, without tables, icons or photos.": "Satu lajur dan tajuk standard, tanpa jadual, ikon atau foto.",
    "Advice stays in the report": "Cadangan kekal dalam laporan",
    "Missing keywords are listed as tips, never added as experience you do not have.": "Kata kunci yang tiada disenaraikan sebagai tip, tidak sekali-kali ditambah sebagai pengalaman yang anda tiada.",
    "See where the draft appears": "Lihat di mana draf dipaparkan",
    "Generated draft · fictional example": "Draf dijana · contoh rekaan",
    "Shown in the report only:": "Dipaparkan dalam laporan sahaja:",
    "add the number of users or the test result to the API project if it is true.": "tambah bilangan pengguna atau keputusan ujian pada projek API jika benar.",
    "Fictional example of a generated ATS resume draft": "Contoh rekaan draf resume ATS yang dijana",
    "Resume feedback": "Maklum balas resume",
    "Sample report · fictional data": "Contoh laporan · data rekaan",
    "Selected role:": "Peranan dipilih:",
    "Database match:": "Padanan pangkalan data:",
    "UTS CS readiness score": "Skor kesediaan UTS CS",
    "Matched evidence": "Bukti yang sepadan",
    "Improve with": "Perbaiki dengan",
    "Next edit": "Suntingan seterusnya",
    "Your resume report": "Laporan resume anda",
    "Your resume,": "Resume anda,",
    "clearly reviewed.": "disemak dengan jelas.",
    "Start here": "Mulakan di sini",
    "Your next edits": "Suntingan seterusnya",
    "Your next edit": "Suntingan seterusnya",
    "Great work! Nothing to fix.": "Syabas! Tiada apa perlu dibaiki.",
    "This check found no edits for this role. Keep adding new projects and results.": "Semakan ini tidak menemui suntingan untuk peranan ini. Teruskan menambah projek dan hasil baharu.",
    "Overview": "Gambaran keseluruhan",
    "Job match": "Padanan kerja",
    "Improve": "Tambah baik",
    "ATS checks": "Semakan ATS",
    "Resume draft": "Draf resume",
    "Resume strengths": "Kekuatan resume",
    "Download your feedback": "Muat turun maklum balas anda",
    "Download PDF report": "Muat turun laporan PDF",
    "Back to home": "Kembali ke laman utama",
    "No resume analysis yet": "Belum ada analisis resume",
    "Your report starts here": "Laporan anda bermula di sini",
    "Opening your report": "Membuka laporan anda",
    "Checking for a saved analysis...": "Menyemak analisis yang disimpan...",
    "My account": "Akaun saya",
    "Account access": "Akses akaun",
    "Guest": "Tetamu",
    "Your account": "Akaun anda",
    "Sign in or create an account": "Log masuk atau cipta akaun",
    "Sign in": "Log masuk",
    "Sign up": "Daftar",
    "Log in": "Log masuk",
    "Log In": "Log masuk",
    "Create Account": "Cipta akaun",
    "User info": "Maklumat pengguna",
    "Settings": "Tetapan",
    "History": "Sejarah",
    "Log out": "Log keluar",
    "Your profile": "Profil anda",
    "Add a photo and keep the name on your account up to date.": "Tambah foto dan pastikan nama akaun anda terkini.",
    "UTS CS Career Navigator account": "Akaun UTS CS Career Navigator",
    "Upload photo": "Muat naik foto",
    "Remove": "Buang",
    "Full name": "Nama penuh",
    "Verified email": "E-mel yang disahkan",
    "Email": "E-mel",
    "Password": "Kata laluan",
    "New password": "Kata laluan baharu",
    "Current password": "Kata laluan semasa",
    "Save name": "Simpan nama",
    "Email changes need verification.": "Perubahan e-mel memerlukan pengesahan.",
    "Change email in Settings": "Tukar e-mel dalam Tetapan",
    "Account security": "Keselamatan akaun",
    "Manage your verified email and password.": "Urus e-mel yang disahkan dan kata laluan anda.",
    "Change email": "Tukar e-mel",
    "New email": "E-mel baharu",
    "Verification PIN": "PIN pengesahan",
    "Password change PIN": "PIN penukaran kata laluan",
    "Send PIN": "Hantar PIN",
    "Confirm new email": "Sahkan e-mel baharu",
    "Update password": "Kemas kini kata laluan",
    "Forgot password?": "Lupa kata laluan?",
    "Reset Password": "Tetapkan semula kata laluan",
    "Back to Sign in": "Kembali ke Log masuk",
    "Password strength": "Kekuatan kata laluan",
    "Start typing": "Mula menaip",
    "8 or more characters": "8 aksara atau lebih",
    "A letter": "Satu huruf",
    "A number": "Satu nombor",
    "A symbol": "Satu simbol",
    "Open a previous report or remove evaluations you no longer need.": "Buka laporan terdahulu atau buang penilaian yang tidak diperlukan.",
    "Clear history": "Padam sejarah",
    "Done": "Selesai",
    "View report": "Lihat laporan",
    "Delete": "Padam",
    "Welcome to your career workspace.": "Selamat datang ke ruang kerjaya anda.",
    "Sign in to analyze your resume and keep your feedback together, or create a new account to get started.": "Log masuk untuk menganalisis resume dan menyimpan maklum balas, atau cipta akaun baharu untuk bermula.",
    "Ready to make your next move?": "Bersedia untuk langkah seterusnya?",
    "Choose Sign in or Sign up from the account menu.": "Pilih Log masuk atau Daftar daripada menu akaun.",
    "Sign up or log in to continue": "Daftar atau log masuk untuk meneruskan",
    "You need an account before uploading resumes or exporting analysis results.": "Anda memerlukan akaun sebelum memuat naik resume atau mengeksport hasil analisis.",
    "Sign in to continue": "Log masuk untuk meneruskan",
    "Step 1": "Langkah 1",
    "Step 2": "Langkah 2",
    "Upload resume file": "Muat naik fail resume",
    "Choose File": "Pilih fail",
    "Remove file": "Buang fail",
    "Selected document": "Dokumen dipilih",
    "Stop waiting": "Berhenti menunggu",
    "Analyzing resume": "Menganalisis resume",
    "Account options": "Pilihan akaun",
    "Open account options": "Buka pilihan akaun",
    "Close account dialog": "Tutup dialog akaun",
    "Your evaluations": "Penilaian anda",
    "8+ chars, 1 letter, 1 number, 1 special character": "8+ aksara, 1 huruf, 1 nombor, 1 aksara khas",
    "Enter a new password": "Masukkan kata laluan baharu",
    "6-digit PIN": "PIN 6 digit",
    "Your full name": "Nama penuh anda",
    "Your password": "Kata laluan anda",
    "Search database roles or type your own": "Cari peranan atau taip pilihan anda",
    "Search roles": "Cari peranan",
    "A sample report, clearly explained.": "Contoh laporan yang diterangkan dengan jelas.",
    "A score starts the conversation. The details help you decide what to improve next.": "Skor ialah titik permulaan. Butirannya membantu anda memilih penambahbaikan seterusnya.",
    "A stronger bullet starts with what you did.": "Poin yang lebih kuat bermula dengan tindakan anda.",
    "A student resume feedback project at the University of Technology Sarawak, Malaysia.": "Projek maklum balas resume pelajar di University of Technology Sarawak, Malaysia.",
    "About this project": "Tentang projek ini",
    "A PIN will be sent to your current verified email.": "PIN akan dihantar ke e-mel semasa yang disahkan.",
    "Add a resume with readable text for the clearest analysis.": "Tambahkan resume dengan teks yang boleh dibaca untuk analisis yang paling jelas.",
    "Administrator email is managed separately. Contact the system owner if it needs to change.": "E-mel pentadbir diurus secara berasingan. Hubungi pemilik sistem jika perlu diubah.",
    "Administrator email is managed separately.": "E-mel pentadbir diurus secara berasingan.",
    "After analysis, this area will generate a stronger ATS resume draft using the database role fit, missing keywords, and feedback.": "Selepas analisis, bahagian ini akan menghasilkan draf resume ATS yang lebih kuat berdasarkan padanan peranan, kata kunci yang kurang dan maklum balas.",
    "Assessment summary": "Ringkasan penilaian",
    "ATS Feedback": "Maklum balas ATS",
    "ATS Quality Criteria": "Kriteria kualiti ATS",
    "ATS Readiness Check": "Semakan kesediaan ATS",
    "ATS resume builder": "Pembina resume ATS",
    "ATS Resume Preview": "Pratonton resume ATS",
    "Before you begin": "Sebelum anda bermula",
    "Build an improved draft": "Bina draf yang lebih baik",
    "Built for students learning to improve a resume": "Dibina untuk pelajar yang ingin menambah baik resume",
    "Cancel": "Batal",
    "Delete account": "Padam akaun",
    "Permanently delete your account, profile photo, saved reports, uploaded resume files, and download history. This cannot be undone.": "Padam akaun, foto profil, laporan tersimpan, fail resume yang dimuat naik dan sejarah muat turun anda secara kekal. Tindakan ini tidak boleh dibatalkan.",
    "Delete your account?": "Padam akaun anda?",
    "This permanently deletes:": "Tindakan ini memadam secara kekal:",
    "Your profile, name, email, and photo": "Profil, nama, e-mel dan foto anda",
    "All saved reports and uploaded resume files": "Semua laporan tersimpan dan fail resume yang dimuat naik",
    "Your download history": "Sejarah muat turun anda",
    "You will be signed out and the account cannot be recovered.": "Anda akan dilog keluar dan akaun tidak boleh dipulihkan.",
    "You can now confirm below.": "Anda kini boleh mengesahkan di bawah.",
    "To confirm, type your account email:": "Untuk mengesahkan, taip e-mel akaun anda:",
    "Delete my account": "Padam akaun saya",
    "Deleting...": "Memadam...",
    "Your account and all of its data have been deleted.": "Akaun anda dan semua datanya telah dipadam.",
    "The email you typed does not match your account.": "E-mel yang anda taip tidak sepadan dengan akaun anda.",
    "Current password is incorrect.": "Kata laluan semasa tidak betul.",
    "Could not delete your account.": "Akaun anda tidak dapat dipadam.",
    "Change password": "Tukar kata laluan",
    "Check your resume": "Semak resume anda",
    "Check the file used for this analysis, build an updated draft, or save the full feedback report.": "Semak fail yang digunakan untuk analisis ini, bina draf terkini atau simpan laporan penuh.",
    "Choose a database role, or keep your own wording as a custom target.": "Pilih peranan pangkalan data atau gunakan peranan anda sendiri.",
    "Choose a role": "Pilih peranan",
    "Choose a role, upload your resume, and see the evidence and improvements in your report.": "Pilih peranan, muat naik resume anda dan lihat bukti serta cadangan dalam laporan.",
    "Choose a target role if you have one, then add a resume. We will show the match evidence and practical improvements.": "Pilih peranan sasaran jika ada, kemudian muat naik resume. Kami akan tunjukkan bukti padanan dan cadangan praktikal.",
    "Choose a resume on the home page to see your role match, ATS checks, and practical next steps. If you have a saved report, sign in and open History. You can also view a clearly labelled sample.": "Pilih resume pada laman utama untuk melihat padanan peranan, semakan ATS dan langkah seterusnya. Jika anda ada laporan tersimpan, log masuk dan buka Sejarah. Anda juga boleh melihat contoh yang dilabel dengan jelas.",
    "Communication, teamwork, and leadership signals.": "Bukti komunikasi, kerja berpasukan dan kepimpinan.",
    "Complete the new password requirements before requesting a PIN.": "Lengkapkan syarat kata laluan baharu sebelum meminta PIN.",
    "Complete your email and new password before requesting a PIN.": "Isi e-mel dan kata laluan baharu sebelum meminta PIN.",
    "Complete your name, email, and password before requesting a PIN.": "Isi nama, e-mel dan kata laluan sebelum meminta PIN.",
    "Connect evidence to the target role": "Kaitkan bukti dengan peranan sasaran",
    "Current selected role": "Peranan semasa yang dipilih",
    "Data use for UTS CS Career Navigator": "Penggunaan data untuk UTS CS Career Navigator",
    "Database comparison": "Perbandingan pangkalan data",
    "Database job roles": "Peranan kerja dalam pangkalan data",
    "Database match:": "Padanan pangkalan data:",
    "Database role:": "Peranan pangkalan data:",
    "Database mapping will appear here.": "Pemetaan pangkalan data akan dipaparkan di sini.",
    "Do not upload confidential or third-party information without permission. This tool is for educational feedback, so review its suggestions before using them in an application.": "Jangan muat naik maklumat sulit atau milik pihak lain tanpa kebenaran. Alat ini memberi maklum balas pendidikan; semak cadangannya sebelum menggunakannya dalam permohonan kerja.",
    "Do not upload confidential or third-party information without permission. Review the feedback before using it in a job application.": "Jangan muat naik maklumat sulit atau milik pihak lain tanpa kebenaran. Semak maklum balas sebelum menggunakannya dalam permohonan kerja.",
    "Do not upload confidential or third-party material unless you have permission to do so.": "Jangan muat naik bahan sulit atau milik pihak lain tanpa kebenaran.",
    "Download PDF": "Muat turun PDF",
    "Drop resume here or choose file": "Letakkan resume di sini atau pilih fail",
    "Education & skills": "Pendidikan & kemahiran",
    "Email verification PIN": "PIN pengesahan e-mel",
    "Enter a new email and your current password to request a PIN.": "Masukkan e-mel baharu dan kata laluan semasa untuk meminta PIN.",
    "Evidence match and ATS feedback. Not a hiring probability.": "Padanan bukti dan maklum balas ATS. Bukan kebarangkalian diterima kerja.",
    "Evidence match and ATS feedback, not a hiring probability.": "Padanan bukti dan maklum balas ATS, bukan kebarangkalian diterima kerja.",
    "See what makes up this score": "Lihat bahagian skor ini",
    "Hide score parts": "Sembunyikan bahagian skor",
    "Score pending": "Skor belum tersedia",
    "ATS format": "Format ATS",
    "Lowest": "Terendah",
    "Unlikely to pass ATS screening for this role yet.": "Belum berkemungkinan melepasi saringan ATS untuk peranan ini.",
    "Some useful evidence, but keywords, proof, or format need work.": "Ada bukti berguna, tetapi kata kunci, bukti atau format perlu diperbaiki.",
    "Usable, but not fully optimized for this role yet.": "Boleh digunakan, tetapi belum dioptimumkan sepenuhnya untuk peranan ini.",
    "Strong role and ATS alignment; small improvements are still possible.": "Padanan peranan dan ATS yang kukuh; penambahbaikan kecil masih boleh dibuat.",
    "How the score is worked out": "Cara skor dikira",
    "TF-IDF text similarity": "Persamaan teks TF-IDF",
    "How this affects your score": "Kesan kepada skor anda",
    "Low risk": "Risiko rendah",
    "Medium risk": "Risiko sederhana",
    "High risk": "Risiko tinggi",
    "Format": "Format",
    "Photo": "Foto",
    "Parsing": "Penghuraian",
    "Structure": "Struktur",
    "Timeline": "Garis masa",
    "Contact": "Hubungan",
    "Impact": "Impak",
    "Length": "Panjang",
    "Skills": "Kemahiran",
    "Evidence-match scores from resume text and database requirements.": "Skor padanan bukti daripada teks resume dan keperluan pangkalan data.",
    "Evidence To Keep": "Bukti yang perlu dikekalkan",
    "Experience": "Pengalaman",
    "Experience Alignment": "Padanan pengalaman",
    "Explore": "Teroka",
    "Explore the feedback": "Teroka maklum balas",
    "Explore the sample report": "Teroka contoh laporan",
    "Feedback": "Maklum balas",
    "Feedback will appear here after analysis.": "Maklum balas akan dipaparkan di sini selepas analisis.",
    "File reviewed": "Fail disemak",
    "File Type": "Jenis fail",
    "Final role used": "Peranan akhir yang digunakan",
    "Fictional example - not for submission.": "Contoh rekaan - bukan untuk dihantar.",
    "Fictional sample": "Contoh rekaan",
    "Full feedback report": "Laporan maklum balas penuh",
    "Generate Optimized Resume": "Jana resume yang dioptimumkan",
    "Generated Draft": "Draf yang dijana",
    "Guidelines for using the UTS CS career tool": "Panduan menggunakan alat kerjaya UTS CS",
    "Hard Skills": "Kemahiran teknikal",
    "How the navigator works": "Cara navigator berfungsi",
    "Important keywords: 0": "Kata kunci penting: 0",
    "Improvement advice shown here only, not included in the PDF download": "Cadangan penambahbaikan dipaparkan di sini sahaja, tidak termasuk dalam muat turun PDF",
    "Included in final score": "Termasuk dalam skor akhir",
    "Inside your report": "Dalam laporan anda",
    "Its role comparisons and ATS checks are guidance for revision, not a guarantee of interviews or employment.": "Perbandingan peranan dan semakan ATS memberi panduan semakan, bukan jaminan temu duga atau pekerjaan.",
    "Keep a copy": "Simpan salinan",
    "Keyword Match": "Padanan kata kunci",
    "Live score components will appear here.": "Komponen skor akan dipaparkan di sini.",
    "Loading available roles...": "Memuatkan peranan yang tersedia...",
    "Loading role list...": "Memuatkan senarai peranan...",
    "Make the API contribution specific": "Terangkan sumbangan API secara khusus",
    "Matched evidence:": "Bukti yang sepadan:",
    "Matched resume signals": "Bukti resume yang sepadan",
    "Matched resume signals will appear here.": "Bukti resume yang sepadan akan dipaparkan di sini.",
    "Methods used in the project": "Kaedah yang digunakan dalam projek",
    "Next Edit": "Suntingan seterusnya",
    "No file selected.": "Tiada fail dipilih.",
    "No resume selected": "Tiada resume dipilih",
    "No role selected": "Tiada peranan dipilih",
    "No role selected.": "Tiada peranan dipilih.",
    "Open the full sample report": "Buka contoh laporan penuh",
    "Or let the tool suggest one.": "Atau biarkan alat mencadangkan peranan.",
    "PDF, PNG, JPG, or JPEG · up to 10 MB": "PDF, PNG, JPG atau JPEG · sehingga 10 MB",
    "Pick a role if you have a specific job in mind.": "Pilih peranan jika anda mempunyai pekerjaan khusus dalam fikiran.",
    "Popular market roles": "Peranan popular di pasaran",
    "Practical feedback from your file.": "Maklum balas praktikal daripada fail anda.",
    "Preview report": "Pratonton laporan",
    "Preview of sections in the results page": "Pratonton bahagian pada halaman keputusan",
    "Preview the complete report here, or save a PDF with your ATS checks, matched evidence, and improvement plan.": "Pratonton laporan penuh di sini atau simpan PDF dengan semakan ATS, bukti padanan dan pelan penambahbaikan.",
    "Preview the report interface.": "Pratonton antara muka laporan.",
    "Privacy Policy": "Dasar Privasi",
    "Privacy policy": "Dasar privasi",
    "Project & policies": "Projek & dasar",
    "Project Evidence": "Bukti projek",
    "Projects, internships, and measurable outcomes.": "Projek, latihan industri dan hasil yang boleh diukur.",
    "Put your feedback to work": "Gunakan maklum balas anda",
    "Quality checks will appear here after analysis.": "Semakan kualiti akan dipaparkan di sini selepas analisis.",
    "Recommendation details will appear after analysis.": "Butiran cadangan akan dipaparkan selepas analisis.",
    "Recommended job fit will appear here.": "Cadangan padanan kerja akan dipaparkan di sini.",
    "Research Credits": "Kredit penyelidikan",
    "Research credits": "Kredit penyelidikan",
    "Resume": "Resume",
    "Resume check": "Semakan resume",
    "Resume evidence ranking": "Kedudukan bukti resume",
    "Resume Generator Strategy": "Strategi penjana resume",
    "Review or save your feedback": "Semak atau simpan maklum balas",
    "Role": "Peranan",
    "Role Fit Recommendation": "Cadangan padanan peranan",
    "Role mapping pending.": "Pemetaan peranan belum tersedia.",
    "Run an analysis to check resume format, language, contact details, and parsing risks.": "Jalankan analisis untuk menyemak format resume, bahasa, butiran hubungan dan risiko pembacaan ATS.",
    "Run an analysis to compare the selected job with the best database match.": "Jalankan analisis untuk membandingkan pekerjaan dipilih dengan padanan pangkalan data terbaik.",
    "Run an analysis to see the recommended next actions for the selected role.": "Jalankan analisis untuk melihat tindakan seterusnya yang dicadangkan bagi peranan dipilih.",
    "Run an analysis to see the resume score and role recommendation.": "Jalankan analisis untuk melihat skor resume dan cadangan peranan.",
    "Run an analysis to see what the score means.": "Jalankan analisis untuk memahami maksud skor.",
    "Sample report": "Contoh laporan",
    "Score Components": "Komponen skor",
    "Score conclusion": "Kesimpulan skor",
    "Scroll here to review your report. Close this window to return to your results.": "Tatal di sini untuk menyemak laporan. Tutup tetingkap ini untuk kembali ke keputusan.",
    "Search an available role, enter your own, or skip this step.": "Cari peranan tersedia, taip sendiri atau langkau langkah ini.",
    "Search or enter a target role": "Cari atau taip peranan sasaran",
    "See the exact report screen": "Lihat skrin laporan sebenar",
    "See the kind of feedback you will get": "Lihat contoh maklum balas yang akan diterima",
    "See where your role fits.": "Lihat padanan peranan anda.",
    "Select a point to follow the process.": "Pilih titik untuk mengikuti proses.",
    "Select a target role or let the system suggest one. The report shows the role you chose, its database mapping, and the strongest matching roles.": "Pilih peranan sasaran atau biarkan sistem mencadangkannya. Laporan memaparkan peranan dipilih, padanan pangkalan data dan peranan yang paling sepadan.",
    "Show the result of the cloud project": "Tunjukkan hasil projek awan",
    "Sign in to continue with your resume analysis.": "Log masuk untuk meneruskan analisis resume anda.",
    "Sign in to securely analyze and save your resume. PDF, PNG, JPG, and JPEG are supported.": "Log masuk untuk menganalisis dan menyimpan resume anda dengan selamat. PDF, PNG, JPG dan JPEG disokong.",
    "Soft Skills": "Kemahiran insaniah",
    "Strength is an estimate. Avoid names and common passwords.": "Kekuatan ialah anggaran. Elakkan nama dan kata laluan lazim.",
    "Submission details": "Butiran penyerahan",
    "Target job role": "Peranan kerja sasaran",
    "Tap one to fill the role": "Ketik satu untuk memilih peranan",
    "Technical Fit": "Padanan teknikal",
    "Terms of Service": "Syarat Perkhidmatan",
    "Terms of service": "Syarat perkhidmatan",
    "Templates": "Templat",
    "Resume templates": "Templat resume",
    "Word templates": "Templat Word",
    "Start from a": "Mulakan dengan",
    "resume template.": "templat resume.",
    "One column and standard headings an ATS can read. Pick your field, download the Word file, then replace the [brackets].": "Satu lajur dan tajuk standard yang boleh dibaca ATS. Pilih bidang anda, muat turun fail Word, kemudian gantikan [kurungan].",
    "Loading templates...": "Memuatkan templat...",
    "Templates could not be loaded.": "Templat tidak dapat dimuatkan.",
    "Download Word": "Muat turun Word",
    "Download a template": "Muat turun templat",
    "Fields": "Bidang",
    "Internship": "Latihan industri",
    "Fresh graduate": "Graduan baharu",
    "Experienced": "Berpengalaman",
    "Classic layout": "Susun atur klasik",
    "Modern layout": "Susun atur moden",
    "Compact layout": "Susun atur padat",
    "Software engineer": "Jurutera perisian",
    "Software developer": "Pembangun perisian",
    "Full-stack developer": "Pembangun full-stack",
    "Web developer": "Pembangun web",
    "Java developer": "Pembangun Java",
    "Python developer": "Pembangun Python",
    "QA tester": "Penguji QA",
    "Cybersecurity analyst": "Penganalisis keselamatan siber",
    "Network engineer": "Jurutera rangkaian",
    "Network administrator": "Pentadbir rangkaian",
    "DevOps engineer": "Jurutera DevOps",
    "IT manager": "Pengurus IT",
    "These are the signals the system will preserve when generating the ATS resume draft.": "Bukti inilah yang akan dikekalkan oleh sistem ketika menjana draf resume ATS.",
    "This is fictional sample data, never an analysis of your resume.": "Ini data contoh rekaan, bukan analisis resume anda.",
    "This preview uses fictional sample data.": "Pratonton ini menggunakan data contoh rekaan.",
    "Tools, languages, and role keywords.": "Alat, bahasa pengaturcaraan dan kata kunci peranan.",
    "Top 3 Role Matches": "3 padanan peranan teratas",
    "Top Database Matches": "Padanan pangkalan data teratas",
    "Top role matches will appear after analysis.": "Padanan peranan teratas akan dipaparkan selepas analisis.",
    "Understand the evidence.": "Fahami bukti.",
    "Understand your result": "Fahami keputusan anda",
    "Uploaded resumes are processed to generate ATS feedback, keyword matching, and improvement suggestions.": "Resume yang dimuat naik diproses untuk menghasilkan maklum balas ATS, padanan kata kunci dan cadangan penambahbaikan.",
    "Users are responsible for the accuracy of uploaded resumes and selected target roles.": "Pengguna bertanggungjawab terhadap ketepatan resume yang dimuat naik dan peranan sasaran yang dipilih.",
    "View full report": "Lihat laporan penuh",
    "Waiting for analysis": "Menunggu analisis",
    "We use account details and resume content to provide this educational tool.": "Kami menggunakan butiran akaun dan kandungan resume untuk menyediakan alat pendidikan ini.",
    "We will send a PIN to your new address before switching your account email.": "Kami akan menghantar PIN ke alamat baharu sebelum menukar e-mel akaun anda.",
    "What the analysis found": "Apa yang ditemui oleh analisis",
    "Work Style": "Gaya kerja",
    "Write only what you actually did. Use tools, actions, and outcomes you can support.": "Tulis hanya perkara yang benar-benar anda lakukan. Gunakan alat, tindakan dan hasil yang dapat dibuktikan.",
    "Write with evidence": "Tulis dengan bukti",
    "Your files and next steps": "Fail dan langkah seterusnya",
    "Your matched resume signals will appear here.": "Bukti resume anda yang sepadan akan dipaparkan di sini.",
    "Your next draft starts here": "Draf seterusnya bermula di sini",
    "Your next three edits": "Tiga suntingan seterusnya",
    "Your resume, clearly reviewed.": "Resume anda, disemak dengan jelas.",
    "Your role comparison and resume evidence appear below.": "Perbandingan peranan dan bukti resume anda dipaparkan di bawah.",
    "insights.": "wawasan.",
    "Actions": "Tindakan",
    "Admin account": "Akaun pentadbir",
    "Admin workspace": "Ruang kerja pentadbir",
    "Resume checks at a glance": "Semakan resume sepintas lalu",
    "Period": "Tempoh",
    "All time": "Sepanjang masa",
    "Last 7 days": "7 hari lepas",
    "Last 30 days": "30 hari lepas",
    "Custom": "Pilih tarikh",
    "From": "Dari",
    "To": "Hingga",
    "Hide names": "Sembunyikan nama",
    "Students only. Checks made with admin accounts are left out.": "Pelajar sahaja. Semakan menggunakan akaun pentadbir tidak dikira.",
    "Resume checks per day": "Semakan resume setiap hari",
    "Table": "Jadual",
    "Chart": "Carta",
    "Each bar is one day. A taller bar means more resumes were checked that day.": "Setiap bar ialah satu hari. Bar yang lebih tinggi bermakna lebih banyak resume disemak pada hari itu.",
    "Score bands": "Julat skor",
    "How the checks split across the three score ranges.": "Pembahagian semakan mengikut tiga julat skor.",
    "Score change when students checked again": "Perubahan skor apabila pelajar menyemak semula",
    "Each row is one student who checked the same role more than once: first check, then latest check.": "Setiap baris ialah seorang pelajar yang menyemak peranan yang sama lebih daripada sekali: semakan pertama, kemudian semakan terkini.",
    "Roles students compared with": "Peranan yang dibandingkan oleh pelajar",
    "The job roles chosen or detected most often.": "Peranan kerja yang paling kerap dipilih atau dikesan.",
    "Most common ATS issues": "Isu ATS paling biasa",
    "Format problems found most often, by number of checks.": "Masalah format yang paling kerap ditemui, mengikut bilangan semakan.",
    "Most often missing keywords": "Kata kunci yang paling kerap tiada",
    "Role keywords the feedback asked students to add.": "Kata kunci peranan yang diminta oleh maklum balas untuk ditambah.",
    "What the role requirements are about.": "Perkara yang diliputi oleh keperluan peranan.",
    "How many job roles are in each family.": "Bilangan peranan kerja dalam setiap keluarga.",
    "Skills required by the largest number of roles.": "Kemahiran yang diperlukan oleh paling banyak peranan.",
    "Words used most often in the role requirements.": "Perkataan yang paling kerap digunakan dalam keperluan peranan.",
    "Students who checked": "Pelajar yang menyemak",
    "Student accounts with at least one resume check.": "Akaun pelajar dengan sekurang-kurangnya satu semakan resume.",
    "Resume checks": "Semakan resume",
    "Resumes analysed in this period.": "Resume yang dianalisis dalam tempoh ini.",
    "Average score": "Skor purata",
    "Average UTS CS Readiness Score of these checks.": "Purata Skor Kesediaan UTS CS bagi semakan ini.",
    "Improved after checking again": "Bertambah baik selepas semakan semula",
    "Students whose score rose for the same role.": "Pelajar yang skornya meningkat bagi peranan yang sama.",
    "Optimised resumes downloaded": "Resume dioptimumkan dimuat turun",
    "Drafts students downloaded after the feedback.": "Draf yang dimuat turun oleh pelajar selepas maklum balas.",
    "No resume checks in this period.": "Tiada semakan resume dalam tempoh ini.",
    "First check": "Semakan pertama",
    "Latest check": "Semakan terkini",
    "Week of": "Minggu bermula",
    "Day": "Hari",
    "Checks": "Semakan",
    "Score band": "Julat skor",
    "Share": "Bahagian",
    "Student": "Pelajar",
    "First": "Pertama",
    "Latest": "Terkini",
    "Change": "Perubahan",
    "Keywords now found": "Kata kunci kini ditemui",
    "ATS issue": "Isu ATS",
    "Keyword": "Kata kunci",
    "Requirement type": "Jenis keperluan",
    "Role family": "Keluarga peranan",
    "Roles": "Peranan",
    "Mentions": "Sebutan",
    "Email hidden": "E-mel disembunyikan",
    "Before": "Sebelum",
    "Checking access": "Menyemak akses",
    "Date": "Tarikh",
    "Edit User": "Sunting pengguna",
    "Est. After": "Anggaran selepas",
    "Checked again": "Disemak semula",
    "Improved": "Bertambah baik",
    "Avg. change": "Purata perubahan",
    "Fixed an ATS issue": "Membaiki isu ATS",
    "No student has checked the same role twice yet.": "Belum ada pelajar yang menyemak peranan yang sama dua kali.",
    "Evaluations": "Penilaian",
    "Gain": "Peningkatan",
    "Last Evaluation": "Penilaian terakhir",
    "Latest Score": "Skor terkini",
    "Live activity": "Aktiviti semasa",
    "Name": "Nama",
    "Preparing admin insights": "Menyediakan wawasan pentadbir",
    "Recent Resume Evaluations": "Penilaian resume terkini",
    "Registered Users": "Pengguna berdaftar",
    "Requirement Types": "Jenis keperluan",
    "Requirements": "Keperluan",
    "Review account activity, resume evaluations, and the job-role dataset.": "Semak aktiviti akaun, penilaian resume dan set data peranan kerja.",
    "Role Families": "Kumpulan peranan",
    "Save User": "Simpan pengguna",
    "System": "Sistem",
    "This dashboard is available to signed-in administrators.": "Papan pemuka ini tersedia kepada pentadbir yang telah log masuk.",
    "Top Skill Keywords": "Kata kunci kemahiran teratas",
    "Top Text Keywords": "Kata kunci teks teratas",
    "Try again": "Cuba lagi",
    "User": "Pengguna",
    "User Account": "Akaun pengguna",
    "Unable to load history.": "Tidak dapat memuatkan sejarah.",
    "Could not save your name.": "Tidak dapat menyimpan nama anda.",
    "Name updated.": "Nama telah dikemas kini.",
    "Could not upload your photo.": "Tidak dapat memuat naik foto anda.",
    "Photo updated.": "Foto telah dikemas kini.",
    "Could not remove your photo.": "Tidak dapat membuang foto anda.",
    "Photo removed.": "Foto telah dibuang.",
    "Could not change your email.": "Tidak dapat menukar e-mel anda.",
    "Email updated and verified.": "E-mel telah dikemas kini dan disahkan.",
    "No saved evaluations yet.": "Belum ada penilaian tersimpan.",
    "No past evaluations found.": "Tiada penilaian terdahulu ditemui.",
    "View Sample Evaluation": "Lihat contoh penilaian",
    "View": "Lihat",
    "Score": "Skor",
    "Open a sample evaluated resume to see the score, feedback, recommendation, and generated resume flow.": "Buka contoh resume yang dinilai untuk melihat skor, maklum balas, cadangan dan aliran penjanaan resume.",
    "Open a sample evaluated resume to explore the complete analysis flow.": "Buka contoh resume yang dinilai untuk meneroka keseluruhan aliran analisis.",
    "Open report": "Buka laporan",
    "Delete report": "Padam laporan",
    "Could not delete this report.": "Tidak dapat memadam laporan ini.",
    "Could not clear history.": "Tidak dapat memadam sejarah.",
    "History cleared.": "Sejarah telah dipadam.",
    "Loading history...": "Memuatkan sejarah...",
    "Loading saved reports...": "Memuatkan laporan tersimpan...",
    "Could not load saved reports. Showing reports on this device.": "Tidak dapat memuatkan laporan tersimpan. Memaparkan laporan pada peranti ini.",
    "Only on this device": "Hanya pada peranti ini",
    "Could not open this saved report.": "Tidak dapat membuka laporan tersimpan ini.",
    "Clear all saved reports from this account and device?": "Padam semua laporan tersimpan daripada akaun dan peranti ini?",
    "Could not clear saved reports.": "Tidak dapat memadam laporan tersimpan.",
    "Delete this report from your account?": "Padam laporan ini daripada akaun anda?",
    "(optional)": "(pilihan)",
    "Analyze resume": "Analisis resume",
    "Checking the file...": "Menyemak fail...",
    "Could not extract any text from the uploaded image. Please upload a clearer screenshot/photo or export the resume as a text-based PDF.": "Tiada teks dapat dibaca daripada imej yang dimuat naik. Sila muat naik tangkapan skrin atau foto yang lebih jelas, atau eksport resume sebagai PDF berasaskan teks.",
    "Could not extract any text from the uploaded PDF. This usually happens when the resume is scanned or image-only. Please export the resume as a text-based PDF and upload it again.": "Tiada teks dapat dibaca daripada PDF yang dimuat naik. Ini biasanya berlaku apabila resume diimbas atau hanya mengandungi imej. Sila eksport resume sebagai PDF berasaskan teks dan muat naik semula.",
    "Before · vague": "Sebelum · kabur",
    "After · your rewrite": "Selepas · tulisan semula anda",
    "Your report flags": "Laporan anda menandakan",
    "Limited measurable impact": "Impak yang boleh diukur adalah terhad",
    "Pattern from your improvement plan: action verb + tool/skill + task + measurable result.": "Corak daripada pelan penambahbaikan anda: kata kerja tindakan + alat/kemahiran + tugas + hasil yang boleh diukur.",
    "The pattern, part by part": "Corak, bahagian demi bahagian",
    "Action verb": "Kata kerja tindakan",
    "Tool / skill": "Alat / kemahiran",
    "Measurable result": "Hasil boleh diukur",
    "Feedback with a": "Maklum balas dengan",
    "Find the story behind": "Fahami cerita di sebalik",
    "clear purpose.": "tujuan yang jelas.",
    "your score.": "skor anda.",
    "If the student measured deployment time, reliability, or usage, add the verified number to the project bullet.": "Jika pelajar mengukur masa pelaksanaan, kebolehpercayaan atau penggunaan, tambahkan angka yang disahkan pada poin projek.",
    "It offers guidance for resume preparation. It is not an official university service or an employer's hiring system.": "Ia memberi panduan penyediaan resume. Ini bukan perkhidmatan rasmi universiti atau sistem pengambilan pekerja.",
    "Keep the most relevant project bullets near the top and explain how they demonstrate programming work.": "Letakkan poin projek yang paling relevan di bahagian atas dan terangkan cara poin itu membuktikan kerja pengaturcaraan.",
    "Know what to edit next.": "Ketahui perkara yang perlu disunting seterusnya.",
    "Name the feature or endpoint the student built, the tools used, and the test performed, if those details are true.": "Nyatakan ciri atau endpoint yang dibina, alat yang digunakan dan ujian yang dijalankan jika butirannya benar.",
    "Review evidence and improvements in your report.": "Semak bukti dan cadangan dalam laporan anda.",
    "Score components and matched resume signals make the result easier to read. You can see which keywords, skills, and experience support the match.": "Komponen skor dan bukti resume yang sepadan memudahkan keputusan difahami. Anda boleh melihat kata kunci, kemahiran dan pengalaman yang menyokong padanan.",
    "Scores describe evidence in the resume. They do not predict hiring decisions.": "Skor menggambarkan bukti dalam resume. Skor tidak meramalkan keputusan pengambilan pekerja.",
    "Source:": "Sumber:",
    "Strong": "Kuat",
    "Reset PIN": "PIN tetapan semula",
    "The app uses PDF extraction, optional image OCR, TF-IDF similarity scoring, and simple rule-based feedback generation.": "Aplikasi ini menggunakan pengekstrakan PDF, OCR imej jika perlu, pemarkahan keserupaan TF-IDF dan penjanaan maklum balas berasaskan peraturan mudah.",
    "The app uses PDF text extraction, optional image OCR, TF-IDF similarity scoring, and rule-based feedback generation.": "Aplikasi ini menggunakan pengekstrakan teks PDF, OCR imej jika perlu, pemarkahan keserupaan TF-IDF dan penjanaan maklum balas berasaskan peraturan.",
    "the built-in fictional sample report": "contoh laporan rekaan terbina dalam",
    "Your report flags bullets without a measurable result and suggests one pattern. This fictional example follows it.": "Laporan anda menandakan poin tanpa hasil yang boleh diukur dan mencadangkan satu corak. Contoh rekaan ini mengikut corak itu.",
    "The layout and workflows were shaped to support resume preparation for UTS Computer Science students.": "Susun atur dan aliran kerja direka untuk menyokong penyediaan resume pelajar Sains Komputer UTS.",
    "The report turns gaps into priority actions, then checks resume readability and writing clarity. Use each suggestion only when it reflects your real work.": "Laporan menukar jurang kepada tindakan utama, kemudian menyemak kebolehbacaan resume dan kejelasan penulisan. Gunakan cadangan hanya jika ia mencerminkan kerja sebenar anda.",
    "These panels use the built-in fictional sample's role comparison, score evidence, and next edits. Open the linked report to see the exact screens.": "Panel ini menggunakan contoh rekaan terbina dalam untuk perbandingan peranan, bukti skor dan suntingan seterusnya. Buka laporan berkaitan untuk melihat skrin sebenar.",
    "This educational project was developed at the University of Technology Sarawak (UTS), Malaysia.": "Projek pendidikan ini dibangunkan di University of Technology Sarawak (UTS), Malaysia.",
    "This preview uses the same fictional sample and section names as the results page. Your own report will use your uploaded resume and the role you choose or the one the system suggests.": "Pratonton ini menggunakan contoh rekaan dan nama bahagian yang sama seperti halaman keputusan. Laporan anda sendiri akan menggunakan resume yang dimuat naik dan peranan yang anda pilih atau dicadangkan oleh sistem.",
    "This tool provides resume feedback for UTS Computer Science students and is intended as guidance only.": "Alat ini memberi maklum balas resume kepada pelajar Sains Komputer UTS dan bertujuan sebagai panduan sahaja.",
    "Turn resume feedback into a clearer next step.": "Tukar maklum balas resume kepada langkah seterusnya yang lebih jelas.",
    "Your account stores your name, email, and a password hash. Saved analysis records include text extracted from your resume and a copy of the file you upload. Administrators can view saved reports and uploaded files. Deleting a report or clearing your history removes both.": "Akaun anda menyimpan nama, e-mel dan hash kata laluan. Rekod analisis yang disimpan mengandungi teks yang diekstrak daripada resume anda dan salinan fail yang anda muat naik. Pentadbir boleh melihat laporan dan fail yang disimpan. Memadam laporan atau mengosongkan sejarah akan membuang kedua-duanya.",
    "Your skills and projects matter differently for each role. The navigator reads the evidence in your resume, compares it with a target role, and shows what deserves attention.": "Kemahiran dan projek anda mempunyai kepentingan berbeza mengikut peranan. Navigator membaca bukti dalam resume, membandingkannya dengan peranan sasaran dan menunjukkan perkara yang perlu diberi perhatian.",
    "Built for student resume learning": "Dibina untuk pembelajaran resume pelajar",
    "CV Name": "Nama CV",
    "Education markers: 0": "Penanda pendidikan: 0",
    "Experience markers: 0": "Penanda pengalaman: 0",
    "Missing keywords: 0": "Kata kunci yang kurang: 0",
    "Pending": "Belum tersedia",
    "Ready after analysis.": "Tersedia selepas analisis.",
    "Risk: -": "Risiko: -",
    "Skills found: 0": "Kemahiran ditemui: 0",
    "Submitted": "Dihantar",
    "This complete target-role reference is not the user's resume and was not generated from the user's experience.": "Rujukan penuh peranan sasaran ini bukan resume pengguna dan tidak dijana daripada pengalaman pengguna.",
    "This student project was developed for University of Technology Sarawak (UTS), Malaysia. It provides educational resume feedback and does not represent an official university recruitment service.": "Projek pelajar ini dibangunkan untuk University of Technology Sarawak (UTS), Malaysia. Ia memberi maklum balas resume untuk pendidikan dan bukan perkhidmatan pengambilan pekerja rasmi universiti.",
    "EMASCO/MASCO Dataset Overview": "Gambaran keseluruhan set data EMASCO/MASCO",
    "Fair": "Sederhana",
    "Needs work": "Perlu diperbaiki",
    "Low readiness": "Kesediaan rendah",
    "Needs improvement": "Perlu penambahbaikan",
    "Good but not complete": "Baik tetapi belum lengkap",
    "Strong readiness": "Kesediaan kukuh",
    "Below 30 means the CV is unlikely to pass ATS screening for the compared role yet.": "Skor bawah 30 bermakna CV mungkin belum melepasi saringan ATS untuk peranan yang dibandingkan.",
    "30-49 means the CV has some useful evidence, but role keywords, proof, or format need stronger work.": "Skor 30-49 bermakna CV mempunyai beberapa bukti berguna, tetapi kata kunci peranan, bukti atau format perlu diperbaiki.",
    "50-79 means the CV is usable, but it is not fully optimized for the compared role yet.": "Skor 50-79 bermakna CV boleh digunakan, tetapi belum dioptimumkan sepenuhnya untuk peranan yang dibandingkan.",
    "80+ means the CV has strong role and ATS alignment, with small improvements still possible.": "Skor 80+ bermakna CV mempunyai padanan peranan dan ATS yang kuat, dengan sedikit ruang penambahbaikan.",
    "not available": "tidak tersedia",
    "No suitable CS role was confirmed. The closest evidence requires human review.": "Tiada peranan CS yang sesuai disahkan. Bukti terdekat memerlukan semakan manusia.",
    "Treat the result as NOT MATCH. Use the selected-field fictional example only as a learning guide and add only evidence you genuinely have.": "Anggap keputusan sebagai TIDAK SEPADAN. Gunakan contoh rekaan bagi bidang dipilih sebagai panduan pembelajaran dan tambahkan hanya bukti sebenar anda.",
    "Review the closest role cards manually. The fallback resume is a fictional learning example, not a job recommendation.": "Semak kad peranan terdekat secara manual. Resume gantian ialah contoh pembelajaran rekaan, bukan cadangan kerja.",
    "Notes use the Top 1 detected role because no job was selected.": "Nota menggunakan peranan teratas yang dikesan kerana tiada pekerjaan dipilih.",
    "Next edit: quantify impact and keep the ATS format clean.": "Suntingan seterusnya: ukur impak dan kekalkan format ATS yang kemas.",
    "No Suitable CS Role Confirmed": "Tiada peranan CS yang sesuai disahkan",
    "REVIEW REQUIRED · NOT MATCH": "SEMAKAN DIPERLUKAN · TIDAK SEPADAN",
    "REVIEW REQUIRED": "SEMAKAN DIPERLUKAN",
    "Top 3 Resume-Matched Roles": "3 peranan teratas yang sepadan dengan resume",
    "Top 3 Closest Evidence Comparisons": "3 perbandingan bukti terdekat",
    "Top 1 Detected Role": "Peranan teratas yang dikesan",
    "Evidence comparisons": "Perbandingan bukti",
    "Not recommendations": "Bukan cadangan",
    "Auto-detected role": "Peranan dikesan secara automatik",
    "Auto preview": "Pratonton automatik",
    "Close role evidence": "Bukti peranan hampir sepadan",
    "Better database fit found": "Padanan pangkalan data yang lebih baik ditemui",
    "Selected role confirmed": "Peranan dipilih disahkan",
    "No selected database role was used.": "Tiada peranan pangkalan data dipilih digunakan.",
    "Used for the final readiness score.": "Digunakan untuk skor kesediaan akhir.",
    "Selected role requires review and is recorded as NOT MATCH.": "Peranan dipilih memerlukan semakan dan direkod sebagai TIDAK SEPADAN.",
    "No job was selected; no suitable role was confirmed.": "Tiada pekerjaan dipilih; tiada peranan sesuai disahkan.",
    "Human review required before choosing a target role.": "Semakan manusia diperlukan sebelum memilih peranan sasaran.",
    "You selected this role. The Top 3 list below shows why another database role matched stronger.": "Anda memilih peranan ini. Senarai 3 teratas di bawah menunjukkan mengapa peranan pangkalan data lain lebih sepadan.",
    "Used for the final ATS score because the resume evidence matches this database role more strongly.": "Digunakan untuk skor ATS akhir kerana bukti resume lebih sepadan dengan peranan pangkalan data ini.",
    "Final comparison role used in this result.": "Peranan perbandingan akhir yang digunakan dalam keputusan ini.",
    "Selected role confirmed as the database match. The Top 3 list below shows nearby alternatives.": "Peranan dipilih disahkan sebagai padanan pangkalan data. Senarai 3 teratas di bawah menunjukkan alternatif hampir sepadan.",
    "Custom role typed by user. The Top 3 list below shows the closest database roles.": "Peranan tersuai ditaip oleh pengguna. Senarai 3 teratas di bawah menunjukkan peranan pangkalan data terdekat.",
    "Used for the final ATS score because it matches the selected role and resume evidence.": "Digunakan untuk skor ATS akhir kerana sepadan dengan peranan dipilih dan bukti resume.",
    "Ready to generate from extracted resume text.": "Sedia menjana daripada teks resume yang diekstrak.",
    "Ready to generate from available analysis context.": "Sedia menjana daripada konteks analisis yang tersedia.",
    "Analyze your own resume to create a draft": "Analisis resume anda sendiri untuk mencipta draf",
    "Resume drafting is available after you analyze your own resume. This report uses fictional sample data.": "Penjanaan draf resume tersedia selepas anda menganalisis resume sendiri. Laporan ini menggunakan data contoh rekaan.",
    "No major missing keyword targets were found for this role.": "Tiada sasaran kata kunci penting yang kurang ditemui untuk peranan ini.",
    "No matched resume signals detected yet.": "Belum ada bukti resume sepadan yang dikesan.",
    "No ATS quality criteria were returned for this analysis.": "Tiada kriteria kualiti ATS dikembalikan untuk analisis ini.",
    "No major ATS quality issues detected.": "Tiada isu besar kualiti ATS dikesan.",
    "No passed checks yet": "Belum ada semakan yang lulus",
    "Issues to fix": "Isu yang perlu dibaiki",
    "Passed checks": "Semakan lulus",
    "Account": "Akaun",
    "Account sections": "Bahagian akaun",
    "JPG, PNG, or WebP · up to 10 MB. You can crop it to a square.": "JPG, PNG atau WebP · sehingga 10 MB. Anda boleh memangkasnya menjadi segi empat sama.",
    "Choose an image 10 MB or smaller.": "Pilih imej bersaiz 10 MB atau kurang.",
    "Crop your photo": "Pangkas foto anda",
    "Drag the photo to choose the part to show. Use the slider to zoom.": "Seret foto untuk memilih bahagian yang dipaparkan. Gunakan peluncur untuk mengezum.",
    "Zoom": "Zum",
    "Use photo": "Guna foto",
    "All": "Semua",
    "Today": "Hari ini",
    "7 days": "7 hari",
    "30 days": "30 hari",
    "Admins": "Pentadbir",
    "Users": "Pengguna",
    "Search name, role or file": "Cari nama, peranan atau fail",
    "Search evaluations": "Cari penilaian",
    "Search name or email": "Cari nama atau e-mel",
    "Search users": "Cari pengguna",
    "Filter by date": "Tapis mengikut tarikh",
    "Filter by role": "Tapis mengikut peranan",
    "Previous page": "Halaman sebelumnya",
    "Next page": "Halaman seterusnya",
    "No matching evaluations.": "Tiada penilaian yang sepadan.",
    "No matching users.": "Tiada pengguna yang sepadan.",
    "1 evaluation": "1 penilaian",
    "Admin access": "Akses pentadbir",
    "Open the running app to view insights": "Buka aplikasi yang sedang berjalan untuk melihat wawasan",
    "This saved HTML file cannot verify an admin session or load live account data. Open the website through its app server and sign in with an admin account.": "Fail HTML tersimpan ini tidak dapat mengesahkan sesi pentadbir atau memuatkan data akaun langsung. Buka laman web melalui pelayan aplikasinya dan log masuk dengan akaun pentadbir.",
    "Checking your administrator session and loading live data.": "Menyemak sesi pentadbir anda dan memuatkan data langsung.",
    "Loading admin insights": "Memuatkan wawasan pentadbir",
    "The server is waking up. This can take up to a minute.": "Pelayan sedang dihidupkan. Ini boleh mengambil masa sehingga seminit.",
    "Insights unavailable": "Wawasan tidak tersedia",
    "We couldn't load the admin dashboard": "Kami tidak dapat memuatkan papan pemuka pentadbir",
    "Check that the application server is running and try again.": "Pastikan pelayan aplikasi sedang berjalan dan cuba lagi.",
    "Admin request failed.": "Permintaan pentadbir gagal.",
    "Strong 80-100": "Kukuh 80-100",
    "Fair 60-79": "Sederhana 60-79",
    "Needs Work 0-59": "Perlu diperbaiki 0-59",
    "Job Roles": "Peranan kerja",
    "Avg. Requirements": "Purata keperluan",
    "Detected Skills": "Kemahiran dikesan",
    "Loading dataset overview...": "Memuatkan gambaran set data...",
    "Could not load the dataset overview. Reload the page to try again.": "Tidak dapat memuatkan gambaran set data. Muat semula halaman untuk cuba lagi.",
    "No data available.": "Tiada data tersedia.",
    "Skill": "Kemahiran",
    "Task": "Tugas",
    "Knowledge": "Pengetahuan",
    "Education": "Pendidikan",
    "Tool": "Alat",
    "Database": "Pangkalan data",
    "Data and AI": "Data dan AI",
    "Cybersecurity": "Keselamatan siber",
    "Web and UX": "Web dan UX",
    "Networking and Infrastructure": "Rangkaian dan infrastruktur",
    "Software Development": "Pembangunan perisian",
    "ICT Management": "Pengurusan ICT",
    "Computer Operations": "Operasi komputer",
    "Other ICT": "ICT lain",
    "Deleted user": "Pengguna dipadam",
    "N/A": "Tiada",
    "No evaluations yet.": "Belum ada penilaian.",
    "No registered users yet.": "Belum ada pengguna berdaftar.",
    "Admin": "Pentadbir",
    "Edit user": "Sunting pengguna",
    "Delete user": "Padam pengguna",
    "Edit user account": "Sunting akaun pengguna",
    "Close user editor": "Tutup penyunting pengguna",
    "Leave blank to keep current password": "Biarkan kosong untuk mengekalkan kata laluan semasa",
    "Saving...": "Menyimpan...",
    "User updated.": "Pengguna dikemas kini.",
    "User deleted.": "Pengguna dipadam.",
    "Could not update user.": "Tidak dapat mengemas kini pengguna.",
    "Could not delete user.": "Tidak dapat memadam pengguna.",
    "Report": "Laporan",
    "Saved evaluation": "Penilaian tersimpan",
    "Resume report": "Laporan resume",
    "Close report": "Tutup laporan",
    "Report views": "Paparan laporan",
    "Original file": "Fail asal",
    "Loading report...": "Memuatkan laporan...",
    "Could not load this report.": "Tidak dapat memuatkan laporan ini.",
    "Analysis not found": "Analisis tidak ditemui",
    "Compared role": "Peranan dibandingkan",
    "Review status": "Status semakan",
    "Resume file": "Fail resume",
    "Evaluated": "Dinilai",
    "Score breakdown": "Pecahan skor",
    "Database requirements": "Keperluan pangkalan data",
    "Role evidence": "Bukti peranan",
    "Experience evidence": "Bukti pengalaman",
    "ATS format quality": "Kualiti format ATS",
    "Education / skills evidence": "Bukti pendidikan / kemahiran",
    "Skills found": "Kemahiran ditemui",
    "Matched keywords": "Kata kunci sepadan",
    "Missing keywords": "Kata kunci yang kurang",
    "Closest roles": "Peranan terdekat",
    "Contact details found": "Butiran hubungan ditemui",
    "Phone": "Telefon",
    "Links": "Pautan",
    "Resume excerpt": "Petikan resume",
    "None recorded.": "Tiada direkodkan.",
    "ROLE MATCH AVAILABLE": "PADANAN PERANAN TERSEDIA",
    "Download file": "Muat turun fail",
    "Loading file...": "Memuatkan fail...",
    "Could not load the resume file.": "Tidak dapat memuatkan fail resume.",
    "The original file was not saved for this evaluation. Files are kept for analyses made after file saving was added.": "Fail asal tidak disimpan untuk penilaian ini. Fail hanya disimpan untuk analisis yang dibuat selepas penyimpanan fail ditambah.",
    "The original file was not stored for this evaluation.": "Fail asal tidak disimpan untuk penilaian ini.",
    "Generated draft": "Draf dijana",
    "Generated resume draft": "Draf resume dijana",
    "Building the draft...": "Membina draf...",
    "Could not build the draft.": "Tidak dapat membina draf.",
    "The same draft the user gets from this report.": "Draf yang sama diterima pengguna daripada laporan ini.",
    "Example only: this report gets a fictional example draft.": "Contoh sahaja: laporan ini menerima draf contoh rekaan.",
    "Only a short excerpt was saved, so this draft is incomplete.": "Hanya petikan pendek disimpan, jadi draf ini tidak lengkap.",
    "This file does not look like a resume. Please upload your correct resume.": "Fail ini tidak kelihatan seperti resume. Sila muat naik resume anda yang betul.",
    "Original resume image": "Imej resume asal",
    "PDF preview renderer did not load.": "Pemapar pratonton PDF tidak dimuatkan.",
    "Could not load PDF preview renderer.": "Tidak dapat memuatkan pemapar pratonton PDF.",
    "Since your last check": "Sejak semakan lepas",
    "Your progress": "Kemajuan anda",
    "About the same": "Lebih kurang sama",
    "Now shown in your resume": "Kini ada dalam resume anda",
    "Still missing": "Masih tiada",
    "Better now": "Lebih baik sekarang",
    "Still to do": "Masih perlu dibuat",
    "No longer found": "Tidak lagi ditemui",
    "ATS issues fixed": "Isu ATS dibaiki",
    "ATS issues still open": "Isu ATS belum selesai",
    "None yet": "Belum ada",
    "None": "Tiada",
    "Keyword match": "Padanan kata kunci",
    "Edit your resume, then check it again with the same role. This card will show what improved and what is still missing.": "Sunting resume anda, kemudian semak semula dengan peranan yang sama. Kad ini akan menunjukkan apa yang bertambah baik dan apa yang masih tiada.",
    "Suggested last time and still missing.": "Dicadangkan kali lepas dan masih tiada.",
    "Found in your last check, missing now.": "Ditemui dalam semakan lepas, kini tiada.",
    "Flagged in your last check too.": "Turut ditanda dalam semakan lepas.",
    "Still missing since your last check": "Masih tiada sejak semakan lepas",
    "Restore evidence that disappeared": "Pulihkan bukti yang hilang",
    "Use the exact skill names from the job": "Gunakan nama kemahiran yang tepat seperti dalam kerja",
    "Related-skill evidence": "Bukti kemahiran berkaitan",
    "Skills proven by the tools you named": "Kemahiran yang dibuktikan oleh alat yang anda nyatakan",
    "Counted as met. Write the skill words too, because ATS filters match exact words.": "Dikira dipenuhi. Tulis juga perkataan kemahiran itu kerana penapis ATS memadankan perkataan yang tepat.",
    "proven by": "dibuktikan oleh",
    "Job asks for:": "Kerja memerlukan:",
    "Learning examples": "Contoh pembelajaran",
    "Example resumes for your recommended roles": "Contoh resume untuk peranan yang disyorkan",
    "Your selected role and the three recommended roles all scored below 40%, so example resumes for these roles are shown below. Read them to see what stronger evidence looks like, and add only what is true for you.": "Peranan pilihan anda dan tiga peranan yang disyorkan semuanya mendapat skor di bawah 40%, jadi contoh resume untuk peranan ini ditunjukkan di bawah. Baca contoh ini untuk melihat bukti yang lebih kukuh, dan tambah hanya perkara yang benar tentang anda.",
    "The three recommended roles all scored below 40%, so example resumes for these roles are shown below. Read them to see what stronger evidence looks like, and add only what is true for you.": "Tiga peranan yang disyorkan semuanya mendapat skor di bawah 40%, jadi contoh resume untuk peranan ini ditunjukkan di bawah. Baca contoh ini untuk melihat bukti yang lebih kukuh, dan tambah hanya perkara yang benar tentang anda."
  };
  const dynamicTranslations = [
    [/^Step (\d+) of (\d+)$/, (match) => `Langkah ${match[1]} daripada ${match[2]}`],
    [/^Go to step (\d+)$/, (match) => `Pergi ke langkah ${match[1]}`],
    [/^Resend in ([0-9:]+s?)$/, (match) => `Hantar semula dalam ${match[1]}`],
    [/^Read the warning\. You can confirm in ([0-9]+)s\.$/, (match) => `Baca amaran ini. Anda boleh mengesahkan dalam ${match[1]}s.`],
    [/^Open account for (.+)$/, (match) => `Buka akaun untuk ${match[1]}`],
    [/^(\d+) roles available$/, (match) => `${match[1]} peranan tersedia`],
    [/^(\d+) roles available — scroll or search$/, (match) => `${match[1]} peranan tersedia — tatal atau cari`],
    [/^Open profile for (.+)$/, (match) => `Buka profil untuk ${match[1]}`],
    [/^Compared with (.+)\. Start with the suggested edits below\.$/, (match) => `Dibandingkan dengan ${match[1]}. Mulakan dengan suntingan yang dicadangkan di bawah.`],
    [/^Your next (\d+) edits$/, (match) => `${match[1]} suntingan seterusnya`],
    [/^Top detected role: (.+)\.$/, (match) => `Peranan teratas dikesan: ${match[1]}.`],
    [/^Compared role: (.+)\.$/, (match) => `Peranan perbandingan: ${match[1]}.`],
    [/^Stronger match: (.+) over (.+)\.$/, (match) => `Padanan lebih kuat: ${match[1]} berbanding ${match[2]}.`],
    [/^Next: add evidence for (.+)\.$/, (match) => `Seterusnya: tambah bukti bagi ${match[1]}.`],
    [/^Matched: (.+)\.$/, (match) => `Sepadan: ${match[1]}.`],
    [/^Detected: (.+)\.$/, (match) => `Dikesan: ${match[1]}.`],
    [/^(\d+) experience marker\(s\) found in the resume\.$/, (match) => `${match[1]} penanda pengalaman ditemui dalam resume.`],
    [/^(\d+) found$/, (match) => `${match[1]} ditemui`],
    [/^Recommended: (.+) over (.+)$/, (match) => `Disyorkan: ${match[1]} berbanding ${match[2]}`],
    [/^Recommended: (.+)$/, (match) => `Disyorkan: ${match[1]}`],
    [/^Top Detected Role: (.+)$/, (match) => `Peranan teratas dikesan: ${match[1]}`],
    [/^Review Required: Not a Match for (.+)$/, (match) => `Semakan diperlukan: Tidak sepadan dengan ${match[1]}`],
    [/^Database role: (.+)$/, (match) => `Peranan pangkalan data: ${match[1]}`],
    [/^Closest resume-detected role: (.+)$/, (match) => `Peranan terdekat dikesan daripada resume: ${match[1]}`],
    [/^Skills found: (\d+)$/, (match) => `Kemahiran ditemui: ${match[1]}`],
    [/^Education markers: (\d+)$/, (match) => `Penanda pendidikan: ${match[1]}`],
    [/^Experience markers: (\d+)$/, (match) => `Penanda pengalaman: ${match[1]}`],
    [/^Important keywords: (\d+)$/, (match) => `Kata kunci penting: ${match[1]}`],
    [/^Missing keywords: (\d+)$/, (match) => `Kata kunci yang kurang: ${match[1]}`],
    [/^Ready to analyze: (.+)$/, (match) => `Sedia untuk dianalisis: ${match[1]}`],
    [/^File: (.+)$/, (match) => `Fail: ${match[1]}`],
    [/^Size: (.+)$/, (match) => `Saiz: ${match[1]}`],
    [/^Type: (.+)$/, (match) => `Jenis: ${match[1]}`],
    [/^([\d,]+) evaluations$/, (match) => `${match[1]} penilaian`],
    [/^(\d+)–(\d+) of ([\d,]+)$/, (match) => `${match[1]}–${match[2]} daripada ${match[3]}`],
    [/^([\d,]+) roles$/, (match) => `${match[1]} peranan`],
    [/^View report for (.+)$/, (match) => `Lihat laporan untuk ${match[1]}`],
    [/^Delete user account for (.+)\?$/, (match) => `Padam akaun pengguna untuk ${match[1]}?`],
    [/^(\d+) of (\d+)$/, (match) => `${match[1]} daripada ${match[2]}`],
    [/^Student (\d+)$/, (match) => `Pelajar ${match[1]}`],
    [/^([\d,]+) checks?$/, (match) => `${match[1]} semakan`],
    [/^([\d,]+) requirements?$/, (match) => `${match[1]} keperluan`],
    [/^([\d,]+) mentions?$/, (match) => `${match[1]} sebutan`],
    [/^1 role$/, () => "1 peranan"],
    [/^Resume page (\d+) of (\d+)$/, (match) => `Halaman resume ${match[1]} daripada ${match[2]}`],
    [/^Showing the first (\d+) of (\d+) pages\. Download the file to see the rest\.$/, (match) => `Memaparkan ${match[1]} halaman pertama daripada ${match[2]}. Muat turun fail untuk melihat selebihnya.`],
    [/^First check for (.+)$/, (match) => `Semakan pertama untuk ${match[1]}`],
    [/^Check (\d+) for (.+)$/, (match) => `Semakan ke-${match[1]} untuk ${match[2]}`],
    [/^Compared with your check on (.+)$/, (match) => `Dibandingkan dengan semakan anda pada ${match[1]}`],
    [/^([+-][\d.]+) points$/, (match) => `${match[1]} mata`],
    [/^Still open: (.+)$/, (match) => `Belum selesai: ${match[1]}`],
    [/^Your score rose by ([\d.]+) points since your last check \(([\d.]+) to ([\d.]+)\)\.(?: Now shown: (.+)\.)?$/, (match) => `Skor anda naik ${match[1]} mata sejak semakan lepas (${match[2]} kepada ${match[3]}).${match[4] ? ` Kini ditunjukkan: ${match[4]}.` : ""}`],
    [/^Your score fell by ([\d.]+) points since your last check \(([\d.]+) to ([\d.]+)\)\.(?: No longer found: (.+)\.)?$/, (match) => `Skor anda turun ${match[1]} mata sejak semakan lepas (${match[2]} kepada ${match[3]}).${match[4] ? ` Tidak lagi ditemui: ${match[4]}.` : ""}`],
    [/^Your score is about the same as your last check \(([\d.]+)\)\.(?: Still missing: (.+)\.)?$/, (match) => `Skor anda lebih kurang sama dengan semakan lepas (${match[1]}).${match[2] ? ` Masih tiada: ${match[2]}.` : ""}`]
  ];
  const translatedText = new WeakMap();
  const translatedAttributes = new WeakMap();
  let language = "en";
  try { language = localStorage.getItem(LANGUAGE_KEY) === "ms" ? "ms" : "en"; } catch (error) { /* Storage can be unavailable. */ }

  function translateEnglishToMalay(englishText) {
    if (Object.prototype.hasOwnProperty.call(translations, englishText)) return translations[englishText];
    for (const [pattern, build] of dynamicTranslations) {
      const match = englishText.match(pattern);
      if (match) return build(match);
    }
    return null;
  }

  function translateUiText(englishText) {
    return language === "ms" ? (translateEnglishToMalay(englishText) || englishText) : englishText;
  }

  function translateNode(node) {
    if (!node) return;
    if (node.nodeType === Node.TEXT_NODE) {
      const parent = node.parentElement;
      if (!parent || parent.closest("script,style,noscript,textarea,option,[data-no-translate]")) return;
      const raw = node.nodeValue;
      let original = translatedText.get(node);
      if (original && raw !== original && raw.trim() !== translateEnglishToMalay(original.trim())) original = null;
      if (!original) {
        original = raw;
        if (!translateEnglishToMalay(original.trim())) return;
        translatedText.set(node, original);
      }
      const desired = language === "ms"
        ? original.replace(original.trim(), translateEnglishToMalay(original.trim()))
        : original;
      if (raw !== desired) node.nodeValue = desired;
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE || node.matches("script,style,noscript,textarea,[data-no-translate]")) return;
    ["placeholder", "title", "aria-label"].forEach((attribute) => {
      const raw = node.getAttribute(attribute);
      if (!raw) return;
      let originals = translatedAttributes.get(node);
      let original = originals && originals[attribute];
      if (original && raw !== original && raw !== translateEnglishToMalay(original)) original = null;
      if (!original) {
        original = raw;
        if (!translateEnglishToMalay(original)) return;
        if (!originals) { originals = {}; translatedAttributes.set(node, originals); }
        originals[attribute] = original;
      }
      const desired = language === "ms" ? translateEnglishToMalay(original) : original;
      if (raw !== desired) node.setAttribute(attribute, desired);
    });
    for (const child of node.childNodes) translateNode(child);
  }

  function setLanguage(nextLanguage) {
    language = nextLanguage === "ms" ? "ms" : "en";
    try { localStorage.setItem(LANGUAGE_KEY, language); } catch (error) { /* Keep this page usable. */ }
    document.documentElement.lang = language;
    document.querySelectorAll("[data-language-option]").forEach((button) => {
      const active = button.dataset.languageOption === language;
      button.setAttribute("aria-pressed", String(active));
      button.classList.toggle("is-active", active);
    });
    translateNode(document.body);
  }

  function initializeHeaderAccountControls() {
    const trigger = document.getElementById("openAuthModalBtn");
    if (!trigger) return;
    if (!document.querySelector("[data-header-account-name]")) {
      const name = document.createElement("span");
      name.className = "account-header-name";
      name.dataset.headerAccountName = "";
      name.hidden = true;
      trigger.before(name);
    }
  }

  // Phones (700px and narrower): the header links fold into the menu button on
  // the home and report pages. The open menu drops down under the header; a
  // link, a tap outside, the button, Esc or moving focus away closes it, and so
  // does widening the window past 700px (the links return to the header).
  function initializeHeaderMenu() {
    const button = document.getElementById("siteMenuButton");
    const menu = button ? document.getElementById(button.getAttribute("aria-controls")) : null;
    const nav = button ? button.closest("nav") : null;
    if (!button || !menu || !nav) return;
    const phone = window.matchMedia("(max-width: 700px)");
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let closeTimer = 0;
    const isOpen = () => button.getAttribute("aria-expanded") === "true";

    function openMenu() {
      window.clearTimeout(closeTimer);
      nav.classList.remove("is-menu-closing");
      // Number the links that show (Your report and Admin insights can be
      // hidden) so the rows arrive one after another without gaps.
      Array.from(menu.children)
        .filter((link) => !link.hidden && !link.classList.contains("hidden"))
        .forEach((link, index) => link.style.setProperty("--site-menu-step", String(index)));
      nav.classList.add("is-menu-open");
      button.setAttribute("aria-expanded", "true");
    }

    function closeMenu({ instant = false, focusButton = false } = {}) {
      if (!isOpen()) return;
      button.setAttribute("aria-expanded", "false");
      nav.classList.remove("is-menu-open");
      window.clearTimeout(closeTimer);
      if (instant || reduceMotion.matches || !phone.matches) {
        nav.classList.remove("is-menu-closing");
      } else {
        // Keep the panel on screen while it folds away (0.22s in the CSS).
        nav.classList.add("is-menu-closing");
        closeTimer = window.setTimeout(() => nav.classList.remove("is-menu-closing"), 240);
      }
      if (focusButton) button.focus();
    }

    button.addEventListener("click", () => {
      if (isOpen()) closeMenu();
      else openMenu();
    });
    menu.addEventListener("click", (event) => {
      if (event.target.closest("a")) closeMenu();
    });
    // A tap anywhere else (the dimmed page, the logo, the account button) closes it.
    document.addEventListener("pointerdown", (event) => {
      if (isOpen() && !menu.contains(event.target) && !button.contains(event.target)) closeMenu();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && isOpen()) closeMenu({ focusButton: true });
    });
    nav.addEventListener("focusout", (event) => {
      const next = event.relatedTarget;
      if (isOpen() && next && !menu.contains(next) && next !== button) closeMenu();
    });
    const closeOffPhone = () => {
      if (!phone.matches) closeMenu({ instant: true });
    };
    if (phone.addEventListener) phone.addEventListener("change", closeOffPhone);
    else if (phone.addListener) phone.addListener(closeOffPhone);
    // A page restored with the Back button starts with the menu closed.
    window.addEventListener("pageshow", () => closeMenu({ instant: true }));
  }

  function setTheme(nextTheme) {
    theme = nextTheme === "dark" ? "dark" : "light";
    try { localStorage.setItem(THEME_KEY, theme); } catch (error) { /* Keep this page usable. */ }
    document.documentElement.dataset.theme = theme;
    document.querySelectorAll("[data-theme-option]").forEach((button) => {
      const active = button.dataset.themeOption === theme;
      button.setAttribute("aria-pressed", String(active));
      button.classList.toggle("is-active", active);
    });
  }

  // Settings > Display: language and colour theme, for guests and signed-in users.
  const SUN_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/></svg>';
  const MOON_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.6A8.2 8.2 0 0 1 9.4 4a8.2 8.2 0 1 0 10.6 10.6Z"/></svg>';
  function addDisplaySettings(panel) {
    if (!panel || panel.querySelector(".account-display-card")) return;
    const card = document.createElement("div");
    card.className = "account-settings-card account-display-card";
    card.innerHTML =
      '<h3>Display</h3>' +
      '<p>Your choice is saved in this browser.</p>' +
      '<div class="account-display-row"><span class="account-display-label" id="displayLanguageLabel">Language</span>' +
        '<div class="account-segmented" role="group" aria-labelledby="displayLanguageLabel">' +
          '<button type="button" data-language-option="en" data-no-translate>English</button>' +
          '<button type="button" data-language-option="ms" data-no-translate>Bahasa Melayu</button>' +
        '</div></div>' +
      '<div class="account-display-row"><span class="account-display-label" id="displayThemeLabel">Appearance</span>' +
        '<div class="account-segmented" role="group" aria-labelledby="displayThemeLabel">' +
          '<button type="button" data-theme-option="light">' + SUN_ICON + '<span>Light</span></button>' +
          '<button type="button" data-theme-option="dark">' + MOON_ICON + '<span>Dark</span></button>' +
        '</div></div>';
    card.querySelectorAll("[data-language-option]").forEach((button) => {
      button.addEventListener("click", () => setLanguage(button.dataset.languageOption));
    });
    card.querySelectorAll("[data-theme-option]").forEach((button) => {
      button.addEventListener("click", () => setTheme(button.dataset.themeOption));
    });
    const intro = panel.querySelector(".account-panel-intro");
    (intro || panel.firstElementChild).after(card);
    setTheme(theme);
    setLanguage(language);
  }

  function updateHeaderAccount(user, photoUrl) {
    initializeHeaderAccountControls();
    const trigger = document.getElementById("openAuthModalBtn");
    if (!trigger) return;
    const name = document.querySelector("[data-header-account-name]");
    const icon = trigger.querySelector(".account-header-trigger-icon");
    if (!icon) return;
    if (!trigger._guestIcon) trigger._guestIcon = icon.cloneNode(true);
    const signedIn = Boolean(user);
    trigger.classList.toggle("is-signed-in", signedIn);
    if (name) {
      name.textContent = signedIn ? String(user.full_name || user.email || "Your account") : "";
      name.hidden = !signedIn;
    }
    if (!signedIn) {
      icon.replaceChildren(...Array.from(trigger._guestIcon.childNodes).map((child) => child.cloneNode(true)));
      icon.classList.remove("has-avatar", "has-initials");
      return;
    }
    if (photoUrl) {
      const image = document.createElement("img");
      image.src = photoUrl;
      image.alt = "";
      icon.replaceChildren(image);
      icon.classList.add("has-avatar");
      icon.classList.remove("has-initials");
    } else {
      const initials = String(user.full_name || user.email || "U").trim().split(/\s+/).slice(0, 2)
        .map((part) => part.charAt(0)).join("").toUpperCase() || "U";
      icon.textContent = initials;
      icon.classList.add("has-initials");
      icon.classList.remove("has-avatar");
    }
  }

  function getToastMessage(message, isError = false) {
    if (!isError) {
      return message;
    }
    return /try again/i.test(message) ? message : message + " Please try again.";
  }

  function showToast(message, type = "success") {
    if (!message) {
      return;
    }
    let toastStack = document.getElementById("appToastStack");
    if (!toastStack) {
      toastStack = document.createElement("div");
      toastStack.id = "appToastStack";
      toastStack.className = "toast-stack";
      toastStack.setAttribute("aria-live", "polite");
      document.body.appendChild(toastStack);
    }

    const toast = document.createElement("div");
    toast.className = "app-toast app-toast-" + type;

    const icon = document.createElement("span");
    icon.className = "app-toast-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = type === "error" ? "!" : type === "info" ? "i" : "✓";

    const messageText = document.createElement("span");
    messageText.textContent = message;

    toast.appendChild(icon);
    toast.appendChild(messageText);
    toastStack.appendChild(toast);

    window.setTimeout(() => {
      toast.classList.add("app-toast-hide");
      toast.addEventListener("animationend", () => toast.remove(), { once: true });
    }, 3800);
  }

  // Escape and Tab handling for a dialog opened on top of the account dialog.
  // Stops the events here so the account dialog behind it stays open.
  function bindStackedDialogKeys(dialog, onEscape) {
    dialog.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        onEscape();
        return;
      }
      if (event.key !== "Tab") return;
      event.stopPropagation();
      const focusable = Array.from(dialog.querySelectorAll('button, input, [tabindex="0"]'))
        .filter((item) => !item.matches(":disabled") && item.getClientRects().length);
      if (!focusable.length) return;
      const index = focusable.indexOf(document.activeElement);
      const next = event.shiftKey
        ? focusable[(index <= 0 ? focusable.length : index) - 1]
        : focusable[(index + 1) % focusable.length];
      event.preventDefault();
      next.focus();
    });
  }

  const AVATAR_CROP_OUTPUT_EDGE = 512;

  function loadImageFile(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const image = new Image();
      image.onload = () => resolve({ image, url });
      image.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("Choose a readable JPG, PNG, or WebP image."));
      };
      image.src = url;
    });
  }

  // Let the user drag and zoom a photo inside a square frame. Resolves with a
  // square JPEG blob, or null when cancelled.
  async function openAvatarCropper(file) {
    const { image, url } = await loadImageFile(file);
    const naturalWidth = image.naturalWidth;
    const naturalHeight = image.naturalHeight;
    if (!naturalWidth || !naturalHeight) {
      URL.revokeObjectURL(url);
      throw new Error("Choose a readable JPG, PNG, or WebP image.");
    }

    const previousFocus = document.activeElement;
    const backdrop = document.createElement("div");
    backdrop.className = "avatar-cropper-backdrop";
    backdrop.setAttribute("role", "dialog");
    backdrop.setAttribute("aria-modal", "true");
    backdrop.setAttribute("aria-hidden", "false");
    backdrop.setAttribute("aria-labelledby", "avatarCropperTitle");
    backdrop.innerHTML = `<div class="avatar-cropper">
        <h3 id="avatarCropperTitle">Crop your photo</h3>
        <p>Drag the photo to choose the part to show. Use the slider to zoom.</p>
        <div class="avatar-cropper-stage" tabindex="0" aria-label="Photo position. Use arrow keys to move and + or - to zoom.">
          <img alt="" draggable="false">
        </div>
        <label class="avatar-cropper-zoom"><span>Zoom</span><input type="range" min="1" max="4" step="0.01" value="1" aria-label="Zoom"></label>
        <div class="avatar-cropper-actions">
          <button class="account-secondary" type="button" data-crop-cancel>Cancel</button>
          <button class="account-primary" type="button" data-crop-save>Use photo</button>
        </div>
      </div>`;
    const stage = backdrop.querySelector(".avatar-cropper-stage");
    const preview = stage.querySelector("img");
    const zoomInput = backdrop.querySelector('input[type="range"]');
    const cancelButton = backdrop.querySelector("[data-crop-cancel]");
    const saveButton = backdrop.querySelector("[data-crop-save]");
    preview.src = url;
    document.body.appendChild(backdrop);

    let stageSize = stage.clientWidth || 280;
    let zoom = 1;
    let scale = 1;
    let offsetX = 0;
    let offsetY = 0;

    const coverScale = () => stageSize / Math.min(naturalWidth, naturalHeight);
    const clampOffsets = () => {
      offsetX = Math.min(0, Math.max(stageSize - naturalWidth * scale, offsetX));
      offsetY = Math.min(0, Math.max(stageSize - naturalHeight * scale, offsetY));
    };
    const render = () => {
      clampOffsets();
      preview.style.width = naturalWidth * scale + "px";
      preview.style.height = naturalHeight * scale + "px";
      preview.style.transform = `translate(${offsetX}px, ${offsetY}px)`;
    };
    // Zoom around a point in the frame so that point stays under the pointer.
    const setZoom = (nextZoom, focusX = stageSize / 2, focusY = stageSize / 2) => {
      zoom = Math.min(4, Math.max(1, nextZoom));
      const imageX = (focusX - offsetX) / scale;
      const imageY = (focusY - offsetY) / scale;
      scale = coverScale() * zoom;
      offsetX = focusX - imageX * scale;
      offsetY = focusY - imageY * scale;
      zoomInput.value = String(zoom);
      render();
    };

    scale = coverScale();
    offsetX = (stageSize - naturalWidth * scale) / 2;
    offsetY = (stageSize - naturalHeight * scale) / 2;
    render();

    const onResize = () => {
      const nextSize = stage.clientWidth;
      if (!nextSize || nextSize === stageSize) return;
      const ratio = nextSize / stageSize;
      stageSize = nextSize;
      offsetX *= ratio;
      offsetY *= ratio;
      scale = coverScale() * zoom;
      render();
    };
    window.addEventListener("resize", onResize);

    let drag = null;
    stage.addEventListener("pointerdown", (event) => {
      drag = { id: event.pointerId, x: event.clientX, y: event.clientY, startX: offsetX, startY: offsetY };
      stage.setPointerCapture(event.pointerId);
      stage.classList.add("is-dragging");
    });
    stage.addEventListener("pointermove", (event) => {
      if (!drag || drag.id !== event.pointerId) return;
      offsetX = drag.startX + event.clientX - drag.x;
      offsetY = drag.startY + event.clientY - drag.y;
      render();
    });
    const endDrag = (event) => {
      if (!drag || drag.id !== event.pointerId) return;
      drag = null;
      stage.classList.remove("is-dragging");
    };
    stage.addEventListener("pointerup", endDrag);
    stage.addEventListener("pointercancel", endDrag);
    stage.addEventListener("wheel", (event) => {
      event.preventDefault();
      const bounds = stage.getBoundingClientRect();
      setZoom(zoom * (event.deltaY < 0 ? 1.08 : 1 / 1.08), event.clientX - bounds.left, event.clientY - bounds.top);
    }, { passive: false });
    stage.addEventListener("keydown", (event) => {
      const step = event.shiftKey ? 30 : 10;
      const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
      if (moves[event.key]) {
        event.preventDefault();
        offsetX += moves[event.key][0];
        offsetY += moves[event.key][1];
        render();
      } else if (event.key === "+" || event.key === "=") {
        event.preventDefault();
        setZoom(zoom * 1.1);
      } else if (event.key === "-") {
        event.preventDefault();
        setZoom(zoom / 1.1);
      }
    });
    zoomInput.addEventListener("input", () => setZoom(Number(zoomInput.value) || 1));

    return new Promise((resolve) => {
      const finish = (result) => {
        window.removeEventListener("resize", onResize);
        backdrop.remove();
        URL.revokeObjectURL(url);
        if (previousFocus && typeof previousFocus.focus === "function") previousFocus.focus({ preventScroll: true });
        resolve(result);
      };
      bindStackedDialogKeys(backdrop, () => finish(null));
      backdrop.addEventListener("click", (event) => {
        if (event.target === backdrop) finish(null);
      });
      cancelButton.addEventListener("click", () => finish(null));
      saveButton.addEventListener("click", () => {
        const canvas = document.createElement("canvas");
        canvas.width = AVATAR_CROP_OUTPUT_EDGE;
        canvas.height = AVATAR_CROP_OUTPUT_EDGE;
        const context = canvas.getContext("2d");
        context.fillStyle = "#ffffff";
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.imageSmoothingQuality = "high";
        const sourceSize = stageSize / scale;
        context.drawImage(image, -offsetX / scale, -offsetY / scale, sourceSize, sourceSize, 0, 0, canvas.width, canvas.height);
        saveButton.disabled = true;
        canvas.toBlob((blob) => finish(blob), "image/jpeg", 0.9);
      });
      saveButton.focus({ preventScroll: true });
    });
  }

  // Resend cooldowns survive closing the modal or reloading the page (per tab).
  const PIN_COOLDOWN_STORAGE_KEY = "careerNavigatorPinCooldowns";
  const pinCooldownTimers = new WeakMap();

  function readPinCooldowns() {
    try {
      const stored = JSON.parse(window.sessionStorage.getItem(PIN_COOLDOWN_STORAGE_KEY) || "{}");
      return stored && typeof stored === "object" ? stored : {};
    } catch (error) {
      return {};
    }
  }

  function storePinCooldown(buttonId, until) {
    if (!buttonId) return;
    try {
      const cooldowns = readPinCooldowns();
      if (until) cooldowns[buttonId] = until;
      else delete cooldowns[buttonId];
      window.sessionStorage.setItem(PIN_COOLDOWN_STORAGE_KEY, JSON.stringify(cooldowns));
    } catch (error) {
      // Storage can be unavailable in private mode; the in-page timer still works.
    }
  }

  function getPinCooldownRemaining(button) {
    if (!button) return 0;
    const until = Number(button.dataset.pinCooldownUntil || 0);
    return Math.max(0, Math.ceil((until - Date.now()) / 1000));
  }

  function isPinCoolingDown(button) {
    return getPinCooldownRemaining(button) > 0;
  }

  function formatPinWait(seconds) {
    if (seconds < 60) return seconds + "s";
    const minutes = Math.floor(seconds / 60);
    const rest = seconds % 60;
    return minutes + ":" + String(rest).padStart(2, "0");
  }

  function formatPinWaitWords(seconds) {
    if (seconds < 60) return seconds + " second" + (seconds === 1 ? "" : "s");
    const minutes = Math.ceil(seconds / 60);
    return minutes + " minute" + (minutes === 1 ? "" : "s");
  }

  function runPinCooldown(button) {
    window.clearInterval(pinCooldownTimers.get(button));
    const tick = () => {
      const remaining = getPinCooldownRemaining(button);
      if (remaining <= 0) {
        window.clearInterval(pinCooldownTimers.get(button));
        pinCooldownTimers.delete(button);
        delete button.dataset.pinCooldownUntil;
        storePinCooldown(button.id, 0);
        button.textContent = "Send PIN";
        button.removeAttribute("title");
        button.disabled = false;
        // Pages re-check whether the form is ready to send a PIN.
        button.dispatchEvent(new CustomEvent("pin-cooldown-end", { bubbles: true }));
        return;
      }
      button.disabled = true;
      button.textContent = "Resend in " + formatPinWait(remaining);
      button.title = "You can request another PIN in " + formatPinWaitWords(remaining) + ".";
    };
    tick();
    if (button.dataset.pinCooldownUntil) {
      pinCooldownTimers.set(button, window.setInterval(tick, 1000));
    }
  }

  function startPinCooldown(button, seconds) {
    const waitSeconds = Math.max(0, Math.ceil(Number(seconds) || 0));
    if (!button || !waitSeconds) return;
    const until = Date.now() + waitSeconds * 1000;
    button.dataset.pinCooldownUntil = String(until);
    storePinCooldown(button.id, until);
    runPinCooldown(button);
  }

  function restorePinCooldowns() {
    const cooldowns = readPinCooldowns();
    Object.keys(cooldowns).forEach((buttonId) => {
      const until = Number(cooldowns[buttonId]) || 0;
      const button = document.getElementById(buttonId);
      if (until <= Date.now()) {
        storePinCooldown(buttonId, 0);
      } else if (button) {
        button.dataset.pinCooldownUntil = String(until);
        runPinCooldown(button);
      }
    });
  }

  // A message saved before a redirect, shown once on the next page.
  const FLASH_TOAST_STORAGE_KEY = "careerNavigatorFlashToast";

  function showFlashToast() {
    try {
      const message = sessionStorage.getItem(FLASH_TOAST_STORAGE_KEY);
      if (!message) return;
      sessionStorage.removeItem(FLASH_TOAST_STORAGE_KEY);
      showToast(message, "success");
    } catch (error) {
      // Nothing to show when storage is unavailable.
    }
  }

  function initializeStoredUiState() {
    restorePinCooldowns();
    showFlashToast();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializeStoredUiState, { once: true });
  } else {
    initializeStoredUiState();
  }

  function getPinRetryAfter(response, payload) {
    const fromBody = Number(payload && payload.retry_after_seconds);
    if (fromBody > 0) return fromBody;
    const fromHeader = Number(response.headers.get("Retry-After"));
    return fromHeader > 0 ? fromHeader : 0;
  }

  async function requestAuthPin(email, purpose, button, messageSetter, apiBaseUrl) {
    const cleanEmail = (email || "").trim().toLowerCase();
    if (!cleanEmail) {
      throw new Error("Enter your email address first.");
    }
    if (!isValidEmail(cleanEmail)) {
      throw new Error("Enter a valid email address first.");
    }
    if (isPinCoolingDown(button)) {
      throw new Error("Please wait " + formatPinWaitWords(getPinCooldownRemaining(button)) + " before requesting another PIN.");
    }
    if (button) {
      button.disabled = true;
      button.textContent = "Sending...";
    }
    try {
      const response = await fetch(apiBaseUrl + "/auth/pin/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: cleanEmail, purpose })
      });
      const payload = await response.json().catch(() => ({}));
      if (response.status === 429) {
        const retryAfter = getPinRetryAfter(response, payload);
        startPinCooldown(button, retryAfter);
        throw new Error((payload.detail || "Too many PIN requests.") +
          (retryAfter ? " Try again in " + formatPinWaitWords(retryAfter) + "." : ""));
      }
      if (!response.ok) {
        throw new Error(payload.detail || "Could not send PIN");
      }
      const resendWait = Number(payload.resend_available_in_seconds) || 0;
      startPinCooldown(button, resendWait);
      const devPin = payload.dev_pin ? " Dev PIN: " + payload.dev_pin : "";
      const resendNote = resendWait ? " You can request another PIN in " + formatPinWaitWords(resendWait) + "." : "";
      messageSetter("PIN sent to " + cleanEmail + ". It expires in " + payload.expires_in_minutes + " minutes." + resendNote + devPin);
      showToast("PIN sent successfully. Check your email.", "success");
    } finally {
      if (button && !isPinCoolingDown(button)) {
        button.disabled = false;
        button.textContent = "Send PIN";
      }
    }
  }

  // Live PIN feedback: once six digits are typed, ask the server whether the PIN
  // matches and animate a tick or a cross inside the field.
  const PIN_STATUS_MARKUP =
    '<span class="pin-status-spinner" aria-hidden="true"></span>' +
    '<svg class="pin-status-icon pin-status-ok" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><path d="M7.5 12.5l3 3 6-6.5"></path></svg>' +
    '<svg class="pin-status-icon pin-status-bad" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><path d="M8.5 8.5l7 7"></path><path d="M15.5 8.5l-7 7"></path></svg>';
  const pinStatusControllers = new WeakMap();

  function setPinStatus(input, state) {
    const wrap = input.parentElement;
    if (!wrap || !wrap.classList.contains("pin-status-wrap")) return;
    if (state) wrap.dataset.pinStatus = state;
    else delete wrap.dataset.pinStatus;
    if (state === "invalid") input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
  }

  function attachPinStatus(input, options = {}) {
    if (!input || !input.parentNode || pinStatusControllers.has(input)) return;
    const { emailInput, sendButton, purpose, apiBaseUrl = "", onResult } = options;
    const wrap = document.createElement("div");
    wrap.className = "pin-status-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    wrap.insertAdjacentHTML("beforeend", PIN_STATUS_MARKUP);
    input.classList.add("pin-status-input");

    let timer = 0;
    let sequence = 0;
    // Remember the last answer so retyping the same PIN does not use up another attempt.
    let lastCheck = null;

    const reset = () => {
      window.clearTimeout(timer);
      sequence += 1;
      lastCheck = null;
      setPinStatus(input, "");
    };

    const report = (valid, detail) => {
      if (typeof onResult === "function" && detail) onResult(valid, detail);
    };

    const check = async () => {
      const pin = input.value.trim();
      const email = String(emailInput ? emailInput.value : "").trim().toLowerCase();
      if (!/^[0-9]{6}$/.test(pin) || !isValidEmail(email)) {
        setPinStatus(input, "");
        return;
      }
      const key = email + "|" + pin;
      if (lastCheck && lastCheck.key === key) {
        setPinStatus(input, lastCheck.valid ? "valid" : "invalid");
        return;
      }
      const current = ++sequence;
      setPinStatus(input, "checking");
      try {
        const response = await fetch(apiBaseUrl + "/auth/pin/check", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, purpose, verification_pin: pin })
        });
        const payload = await response.json().catch(() => ({}));
        if (current !== sequence) return;
        if (response.ok || response.status === 429) {
          const valid = Boolean(response.ok && payload.valid);
          const detail = payload.detail || (valid ? "PIN verified." : "Invalid PIN.");
          lastCheck = { key, valid };
          setPinStatus(input, valid ? "valid" : "invalid");
          report(valid, detail);
        } else {
          // No verdict (bad request or server error): leave the field neutral.
          setPinStatus(input, "");
        }
      } catch (error) {
        if (current === sequence) setPinStatus(input, "");
      }
    };

    input.addEventListener("input", () => {
      window.clearTimeout(timer);
      sequence += 1;
      setPinStatus(input, "");
      // Short pause so pasted PINs and the page's digit sanitiser settle first.
      timer = window.setTimeout(check, 200);
    });
    // A different email or a freshly sent PIN makes the previous answer stale.
    if (emailInput) emailInput.addEventListener("input", reset);
    if (sendButton) sendButton.addEventListener("click", reset);
    pinStatusControllers.set(input, { reset });
  }

  function clearPinStatus(input) {
    const controller = input && pinStatusControllers.get(input);
    if (controller) controller.reset();
  }

  function clearProfileSensitiveFields(elements) {
    if (elements.passwordInput) {
      elements.passwordInput.value = "";
      elements.passwordInput.dispatchEvent(new Event("input", { bubbles: true }));
    }
    if (elements.pinInput) elements.pinInput.value = "";
    if (elements.message) {
      elements.message.classList.add("hidden");
      elements.message.textContent = "";
    }
  }

  function populateProfileForm(user, elements) {
    if (!user) {
      return;
    }
    if (elements.nameInput) elements.nameInput.value = user.full_name || "";
    if (elements.emailInput) elements.emailInput.value = user.email || "";
    clearProfileSensitiveFields(elements);
  }

  function setModalOpen(modal, isOpen) {
    if (!modal) {
      return;
    }
    modal.classList.toggle("hidden", !isOpen);
    modal.setAttribute("aria-hidden", isOpen ? "false" : "true");
    document.body.classList.toggle("overflow-hidden", isOpen);
  }

  function createSampleAnalysis() {
    return {
      analysis_title: "UTS CS Career Navigator Resume Analyzer",
      uploaded_resume_name: "fictional_sample_resume.pdf",
      matching_percentage: 87,
      resume_excerpt: "Sample resume excerpt showing strong systems design and Kubernetes experience.",
      resume_text_for_generation: "Example Candidate. Software engineering graduate. Bachelor of Computer Science. Skills: systems design, Kubernetes, Docker, Python, JavaScript, REST APIs, Git. Projects: Designed a cloud deployment project using Docker and Kubernetes. Built backend services and tested API workflows. Improved documentation for a software engineering capstone project.",
      // These document illustrations are fictional, with no identifying details from the
      // personal resumes in Resume_template/real_resume. The stronger example adapts
      // the fictional ATS evaluation fixture; the weak example illustrates vague
      // bullets found in the bad-resume teaching material.
      sample_resume_documents: [
        {
          key: "scored",
          label: "Scored sample",
          tag: "This report's resume",
          name: "Example Candidate",
          role: "Software engineering graduate",
          note: "The 87/100 score and ATS finding on this page apply to this fictional resume only.",
          sections: [
            { heading: "Profile", lines: ["Computer science graduate with cloud deployment and backend project experience."] },
            { heading: "Technical skills", lines: ["Systems design, Docker, Kubernetes, Python, JavaScript, REST APIs, Git"] },
            { heading: "Projects", lines: [
              "Designed a cloud deployment project using Docker and Kubernetes.",
              "Built backend services and tested API workflows.",
              "Improved documentation for a software engineering capstone project."
            ] },
            { heading: "Education", lines: ["Bachelor of Computer Science"] }
          ]
        },
        {
          key: "strong",
          label: "Stronger example",
          tag: "Good evidence example",
          name: "Fictional Developer",
          role: "Software developer",
          note: "A separate fictional example shows specific work and measured outcomes. It is not scored in this report.",
          sections: [
            { heading: "Profile", lines: ["Software developer with experience building web applications, REST APIs, and automated tests."] },
            { heading: "Technical skills", lines: ["Python, Flask, JavaScript, React, SQL, REST APIs, Git, pytest, Docker"] },
            { heading: "Experience", lines: [
              "Built and maintained 14 REST API endpoints for an internal platform used by 180 employees.",
              "Reduced median API response time by 38% through query optimisation and caching.",
              "Expanded automated test coverage from 61% to 86%."
            ] },
            { heading: "Education", lines: ["Bachelor of Computer Science (Software Engineering)"] }
          ]
        },
        {
          key: "weak",
          label: "Needs work example",
          tag: "Vague evidence example",
          name: "Fictional Applicant",
          role: "Software developer applicant",
          note: "This separate teaching example lacks specific tasks, tools, and outcomes. It is not scored in this report.",
          sections: [
            { heading: "Profile", lines: ["Hardworking team player looking for a good opportunity."] },
            { heading: "Skills", lines: ["Computers, programming, teamwork"] },
            { heading: "Work experience", lines: [
              "Helped with computer tasks.",
              "Worked on applications and did testing."
            ] },
            { heading: "Education", lines: ["Studied IT"] }
          ]
        }
      ],
      resume_summary: {
        skills: ["systems design", "kubernetes", "docker"],
        education_markers: ["bachelor"],
        experience_markers: ["cloud deployment project", "backend services project"]
      },
      resume_quality: {
        quality_score: 88,
        risk_level: "Low",
        summary: "ATS quality risk is low. The resume format looks readable and structured.",
        criteria: [
          {
            category: "Format",
            status: "pass",
            title: "Readable resume text detected",
            detail: "The uploaded resume contains text that the parser can extract.",
            suggestion: "Keep using a text-based PDF or a clear, high-resolution resume image."
          },
          {
            category: "Impact",
            status: "warning",
            title: "Limited measurable impact",
            detail: "The resume could use more quantified outcomes.",
            suggestion: "Add users, speed, accuracy, revenue, or time improvements."
          }
        ],
        issues: []
      },
      job_description_analysis: {
        important_keywords: ["kubernetes", "systems design", "docker"],
        missing_keywords: [],
        semantic_matches: [
          { concept: "DevOps", evidence: ["Docker", "Kubernetes"], requirements: ["DevOps practices"] }
        ]
      },
      progress: {
        available: true,
        target_role: "Computer Programmer",
        check_number: 2,
        previous_score: 79,
        current_score: 87,
        score_change: 8,
        trend: "improved",
        components: [
          { key: "keyword_match", label: "Keyword match", previous: 78, current: 87, change: 9 },
          { key: "resume_quality", label: "ATS format quality", previous: 80, current: 88, change: 8 }
        ],
        keywords_now_matched: ["Docker", "Kubernetes"],
        keywords_still_missing: [],
        keywords_no_longer_found: [],
        ats_issues_fixed: ["Incomplete contact details"],
        ats_issues_still_open: ["Limited measurable impact"],
        ats_issues_new: [],
        summary: "Your score rose by 8 points since your last check (79 to 87). Now shown: Docker, Kubernetes."
      },
      compatibility: {
        matching_percentage: 87,
        keyword_match: 87,
        role_evidence: 92,
        resume_quality: 88,
        experience_alignment: 84,
        academic_rigor: 80
      },
      score_breakdown: {
        ats_score: 87,
        keyword_coverage: 87,
        role_evidence: 92,
        experience_alignment: 84,
        academic_rigor: 80,
        resume_quality: 88,
        tfidf_similarity: 72,
        formula: "30% database requirement coverage + 25% role evidence + 15% experience evidence + 20% ATS format quality + 7% education/skills evidence + 3% TF-IDF similarity, with a strong-evidence calibration floor"
      },
      feedback: "Strong keyword match. Quantify your impact in cloud projects.",
      structured_feedback: ["Strong keyword match.", "Quantify impact in cloud projects."],
      summary: "Sample analysis for demo",
      recommendation: "Highlight measurable outcomes in project bullets.",
      target_role: "Computer Programmer",
      selected_role: "Software Engineer",
      role_recommendation: {
        selected_role: "Software Engineer",
        selected_database_role: "Computer Programmer",
        detected_database_role: "Computer Programmer",
        recommended_role: "Computer Programmer",
        recommended_database_role: "Computer Programmer",
        is_different_from_selected: false,
        selected_score: 87,
        recommended_score: 87,
        matched_resume_signals: ["systems", "design", "kubernetes", "docker"],
        recommended_missing_keywords: [],
        selected_missing_keywords: [],
        reason_summary: "The selected role maps to Computer Programmer, and it remains the best database match for this resume.",
        top_role_matches: [
          {
            rank: 1,
            role: "Computer Programmer",
            score: 87,
            confidence_label: "Strong evidence",
            matched_keywords: ["systems", "design", "kubernetes", "docker"],
            missing_keywords: [],
            is_selected_database_role: true,
            is_final_recommended: true,
            reason: "Strong evidence: systems, design, kubernetes, docker."
          },
          {
            rank: 2,
            role: "Software Developer",
            score: 79,
            confidence_label: "Strong evidence",
            matched_keywords: ["software", "development", "testing", "deployment"],
            missing_keywords: ["debugging", "api"],
            is_selected_database_role: false,
            is_final_recommended: false,
            reason: "Strong evidence: software, development, testing, deployment. Improve with: debugging, API."
          },
          {
            rank: 3,
            role: "DevOps Engineer",
            score: 68,
            confidence_label: "Good evidence",
            matched_keywords: ["kubernetes", "docker", "cloud"],
            missing_keywords: ["ci/cd", "monitoring"],
            is_selected_database_role: false,
            is_final_recommended: false,
            reason: "Strong evidence: kubernetes, docker, cloud. Improve with: CI/CD, monitoring."
          }
        ]
      },
      recommendation_module: {
        status: "ready",
        recommended_role: "Computer Programmer",
        summary: "Fictional sample guidance: make the project evidence more specific, then check each edit against real experience before using it.",
        priority_actions: [
          {
            priority: 1,
            category: "impact",
            title: "Show the result of the cloud project",
            detail: "The sample resume names Docker and Kubernetes but gives no measurable project outcome.",
            action: "If the student measured deployment time, reliability, or usage, add the verified number to the project bullet.",
            keywords: ["docker", "kubernetes"],
            source: "fictional_sample"
          },
          {
            priority: 2,
            category: "experience",
            title: "Make the API contribution specific",
            detail: "The sample mentions backend services and API testing without describing the student's own contribution.",
            action: "Name the feature or endpoint the student built, the tools used, and the test performed, if those details are true.",
            keywords: ["api", "testing"],
            source: "fictional_sample"
          },
          {
            priority: 3,
            category: "role_fit",
            title: "Connect evidence to the target role",
            detail: "The sample targets Computer Programmer and already shows systems and deployment skills.",
            action: "Keep the most relevant project bullets near the top and explain how they demonstrate programming work.",
            keywords: ["systems design", "programming"],
            source: "fictional_sample"
          }
        ],
        resume_generation_strategy: {
          target_role: "Computer Programmer",
          strategy_summary: "Fictional example only. Keep proven skills and replace example details with the student's own evidence.",
          keyword_targets: [],
          evidence_to_keep: ["systems design", "kubernetes", "docker"]
        }
      },
      generated_at: new Date().toISOString()
    };
  }

  function writeSampleAnalysisForDemo() {
    const sample = createSampleAnalysis();
    try {
      // Keep a user's most recent real analysis available when they preview the demo.
      // The results page uses its explicit sample URL to choose this record.
      localStorage.setItem("sampleAnalysis", JSON.stringify(sample));
    } catch (error) {
      // The caller can still use the returned sample when storage is unavailable.
    }
    return sample;
  }

  function getHistoryKey() {
    const user = getAuthUser();
    return "analysisHistory_" + (user && user.email ? (user.email || "").toLowerCase() : "guest");
  }

  function loadHistory() {
    try {
      const raw = localStorage.getItem(getHistoryKey()) || "[]";
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
      return [];
    }
  }

  function saveHistory(history) {
    try {
      localStorage.setItem(getHistoryKey(), JSON.stringify(history));
    } catch (error) {
      // Local storage can be unavailable in private browsing or strict browser settings.
    }
  }

  function getAnalysisHistoryKey(analysis, role) {
    if (analysis && analysis.analysis_id) {
      return "analysis-id:" + String(analysis.analysis_id);
    }
    return [
      analysis && analysis.uploaded_resume_name ? analysis.uploaded_resume_name : localStorage.getItem("uploadedResumeName") || "resume.pdf",
      role || localStorage.getItem("selectedJobRole") || "",
      analysis && analysis.generated_at ? analysis.generated_at : "",
      analysis && analysis.matching_percentage !== undefined ? String(analysis.matching_percentage) : ""
    ].join("|");
  }

  function dedupeHistoryItems(items) {
    const seen = new Set();
    return items.filter((item) => {
      const key = item.history_key || getAnalysisHistoryKey(item.full || {}, item.role || "");
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      item.history_key = key;
      return true;
    });
  }

  function saveAnalysisToHistory(analysis, role) {
    if (!analysis) {
      return;
    }
    const history = dedupeHistoryItems(loadHistory());
    const selectedRole = role || localStorage.getItem("selectedJobRole") || "";
    const historyKey = getAnalysisHistoryKey(analysis, selectedRole);
    const exists = history.some((item) => (
      item.history_key || getAnalysisHistoryKey(item.full || {}, item.role || "")
    ) === historyKey);

    if (exists) {
      saveHistory(history.slice(0, 50));
      return;
    }

    history.unshift({
      id: Date.now(),
      uploaded_resume_name: analysis.uploaded_resume_name || localStorage.getItem("uploadedResumeName") || "resume.pdf",
      role: selectedRole,
      matching_percentage: analysis.matching_percentage || analysis.matching_percentage === 0
        ? analysis.matching_percentage
        : (analysis.compatibility && analysis.compatibility.matching_percentage) || 0,
      excerpt: analysis.resume_excerpt || "",
      stored_at: new Date().toISOString(),
      history_key: historyKey,
      full: analysis
    });
    saveHistory(history.slice(0, 50));
  }

  function createAccountWorkspace(options) {
    const modal = options.modal;
    const buttons = modal ? Array.from(modal.querySelectorAll("[data-account-view]")) : [];
    const goButtons = modal ? Array.from(modal.querySelectorAll("[data-account-go]")) : [];
    const panels = modal ? Array.from(modal.querySelectorAll("[data-account-panel]")) : [];
    const apiBaseUrl = options.apiBaseUrl || (window.location.protocol.startsWith("http") ? window.location.origin : "http://127.0.0.1:5000");
    const nameForm = modal && modal.querySelector("#profileNameForm");
    const nameInput = modal && modal.querySelector("#profileNameInput");
    const nameMessage = modal && modal.querySelector("#profileNameMessage");
    const avatarInput = modal && modal.querySelector("#profileAvatarInput");
    const chooseAvatarButton = modal && modal.querySelector("#chooseProfileAvatarBtn");
    const avatarMessage = modal && modal.querySelector("#profileAvatarMessage");
    const removeAvatarButton = modal && modal.querySelector("#removeProfileAvatarBtn");
    const emailForm = modal && modal.querySelector("#profileEmailChangeForm");
    const newEmailInput = modal && modal.querySelector("#profileNewEmailInput");
    const emailPasswordInput = modal && modal.querySelector("#profileEmailPasswordInput");
    const emailPinInput = modal && modal.querySelector("#profileEmailPinInput");
    const sendEmailPinButton = modal && modal.querySelector("#sendProfileEmailPinBtn");
    const emailMessage = modal && modal.querySelector("#profileEmailMessage");
    const emailChangeCard = modal && modal.querySelector("#profileEmailChangeCard");
    const adminEmailNote = modal && modal.querySelector("#profileAdminEmailNote");
    const emailInfoNote = modal && modal.querySelector("#profileEmailInfoNote");
    const deleteAccountCard = modal && modal.querySelector("#profileDeleteAccountCard");
    const openDeleteAccountButton = modal && modal.querySelector("#openDeleteAccountBtn");
    const settingsPanel = modal && modal.querySelector('[data-account-panel="settings"]');
    const securityCards = settingsPanel ? Array.from(settingsPanel.querySelectorAll(".account-settings-card")) : [];
    const settingsTitle = settingsPanel && settingsPanel.querySelector(".account-panel-title");
    const settingsIntro = settingsPanel && settingsPanel.querySelector(".account-panel-intro");
    if (modal) {
      modal.querySelectorAll('[data-account-view="settings"]').forEach((button) => button.removeAttribute("data-account-auth-only"));
      addDisplaySettings(settingsPanel);
    }
    let hasAccount = false;
    let currentView = "info";
    let currentUser = null;
    let avatarEmail = "";
    let avatarRequestId = 0;
    let avatarObjectUrl = null;

    function showMessage(element, message, isError = false) {
      if (!element) return;
      element.textContent = message;
      element.hidden = !message;
      element.classList.toggle("is-error", isError);
    }

    function responseError(payload, fallback) {
      if (typeof payload.detail === "string") return payload.detail;
      if (Array.isArray(payload.detail)) return payload.detail.map((item) => item.msg || String(item)).join(" ");
      return fallback;
    }

    function renderAvatarInitials() {
      const name = currentUser ? String(currentUser.full_name || "Your account") : "Guest";
      const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part.charAt(0)).join("").toUpperCase() || "U";
      modal.querySelectorAll("[data-account-avatar]").forEach((element) => { element.textContent = initials; });
      updateHeaderAccount(currentUser);
    }

    async function refreshAvatar() {
      avatarRequestId += 1;
      const requestId = avatarRequestId;
      if (avatarObjectUrl) {
        URL.revokeObjectURL(avatarObjectUrl);
        avatarObjectUrl = null;
      }
      renderAvatarInitials();
      if (removeAvatarButton) removeAvatarButton.hidden = true;
      if (!currentUser) return;
      try {
        const response = await fetch(apiBaseUrl + "/users/me/avatar?v=" + requestId, {
          credentials: "same-origin",
          cache: "no-store"
        });
        if (!response.ok || requestId !== avatarRequestId) return;
        const blob = await response.blob();
        if (requestId !== avatarRequestId) return;
        avatarObjectUrl = URL.createObjectURL(blob);
        modal.querySelectorAll("[data-account-avatar]").forEach((element) => {
          const image = document.createElement("img");
          image.alt = "";
          image.src = avatarObjectUrl;
          element.replaceChildren(image);
        });
        updateHeaderAccount(currentUser, avatarObjectUrl);
        if (removeAvatarButton) removeAvatarButton.hidden = false;
      } catch (error) {
        // Initials remain visible when there is no photo or the connection fails.
      }
    }

    function clearSensitiveFields() {
      if (newEmailInput) newEmailInput.value = "";
      if (emailPasswordInput) emailPasswordInput.value = "";
      if (emailPinInput) emailPinInput.value = "";
      updateEmailPinAvailability();
      showMessage(emailMessage, "");
      showMessage(nameMessage, "");
      showMessage(avatarMessage, "");
    }

    let emailPinSending = false;
    function updateEmailPinAvailability() {
      if (!sendEmailPinButton) return;
      const newEmail = newEmailInput?.value.trim().toLowerCase() || "";
      const currentEmail = String(currentUser?.email || "").toLowerCase();
      sendEmailPinButton.disabled = emailPinSending || isPinCoolingDown(sendEmailPinButton) || !currentUser || Boolean(currentUser.is_admin) ||
        !isValidEmail(newEmail) || !newEmailInput.checkValidity() || newEmail === currentEmail || !emailPasswordInput?.value.trim();
    }

    function show(view) {
      const allowedViews = hasAccount ? ["info", "settings", "history"] : ["access", "settings"];
      currentView = allowedViews.includes(view) ? view : (hasAccount ? "info" : "access");
      buttons.forEach((button) => {
        const active = button.dataset.accountView === currentView;
        button.classList.toggle("is-active", active);
        if (active) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
      });
      panels.forEach((panel) => { panel.hidden = panel.dataset.accountPanel !== currentView; });
      if (currentView === "history" && typeof options.onHistory === "function") options.onHistory();
    }

    const DELETE_ACCOUNT_WAIT_SECONDS = 5;

    // Remove everything this browser kept for the deleted account.
    function clearDeletedAccountStorage(email) {
      try {
        localStorage.removeItem("analysisHistory_" + String(email || "").toLowerCase());
        LATEST_REPORT_KEYS.forEach((key) => localStorage.removeItem(key));
        REPORT_PREVIEW_KEYS.forEach((key) => {
          localStorage.removeItem(key);
          sessionStorage.removeItem(key);
        });
        sessionStorage.removeItem(PIN_COOLDOWN_STORAGE_KEY);
      } catch (error) {
        // Storage can be unavailable in private browsing; the server data is already gone.
      }
    }

    function openDeleteAccountDialog() {
      if (!currentUser || currentUser.is_admin) return;
      const accountEmail = String(currentUser.email || "").toLowerCase();
      const previousFocus = document.activeElement;
      const dialog = document.createElement("div");
      dialog.className = "account-delete-backdrop";
      dialog.setAttribute("role", "alertdialog");
      dialog.setAttribute("aria-modal", "true");
      dialog.setAttribute("aria-hidden", "false");
      dialog.setAttribute("aria-labelledby", "deleteAccountTitle");
      dialog.setAttribute("aria-describedby", "deleteAccountWarning");
      dialog.innerHTML = `<form class="account-delete-dialog" novalidate>
          <div class="account-delete-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 10v4.5M12 17.5h.01"/></svg></div>
          <h3 id="deleteAccountTitle">Delete your account?</h3>
          <div id="deleteAccountWarning">
            <p>This permanently deletes:</p>
            <ul>
              <li>Your profile, name, email, and photo</li>
              <li>All saved reports and uploaded resume files</li>
              <li>Your download history</li>
            </ul>
            <p class="account-delete-final">You will be signed out and the account cannot be recovered.</p>
          </div>
          <div class="account-delete-timer" role="status" aria-live="polite">
            <div class="account-delete-timer-bar"><span></span></div>
            <p data-delete-timer-text></p>
          </div>
          <fieldset class="account-delete-confirm" disabled>
            <label for="deleteAccountEmailInput">To confirm, type your account email: <strong data-no-translate></strong></label>
            <input id="deleteAccountEmailInput" type="email" autocomplete="off" autocapitalize="off" spellcheck="false">
            <label for="deleteAccountPasswordInput">Current password</label>
            <input id="deleteAccountPasswordInput" type="password" autocomplete="current-password">
          </fieldset>
          <p class="account-inline-message is-error" data-delete-message role="alert" hidden></p>
          <div class="account-delete-actions">
            <button class="account-secondary" type="button" data-delete-cancel>Cancel</button>
            <button class="account-danger" type="submit" data-delete-submit disabled>Delete my account</button>
          </div>
        </form>`;
      const form = dialog.querySelector("form");
      const timerText = dialog.querySelector("[data-delete-timer-text]");
      const timer = dialog.querySelector(".account-delete-timer");
      const confirmFields = dialog.querySelector(".account-delete-confirm");
      const emailInput = dialog.querySelector("#deleteAccountEmailInput");
      const passwordInput = dialog.querySelector("#deleteAccountPasswordInput");
      const message = dialog.querySelector("[data-delete-message]");
      const cancelButton = dialog.querySelector("[data-delete-cancel]");
      const submitButton = dialog.querySelector("[data-delete-submit]");
      dialog.querySelector("label strong").textContent = accountEmail;
      dialog.style.setProperty("--delete-wait", DELETE_ACCOUNT_WAIT_SECONDS + "s");
      document.body.appendChild(dialog);

      let deleting = false;
      let ready = false;
      let remaining = DELETE_ACCOUNT_WAIT_SECONDS;
      const renderTimer = () => {
        timerText.textContent = "Read the warning. You can confirm in " + remaining + "s.";
      };
      renderTimer();
      const countdown = window.setInterval(() => {
        remaining -= 1;
        if (remaining > 0) return renderTimer();
        window.clearInterval(countdown);
        ready = true;
        timer.classList.add("is-done");
        timerText.textContent = "You can now confirm below.";
        confirmFields.disabled = false;
        emailInput.focus({ preventScroll: true });
      }, 1000);

      const updateSubmit = () => {
        submitButton.disabled = deleting || !ready
          || emailInput.value.trim().toLowerCase() !== accountEmail || !passwordInput.value;
      };
      emailInput.addEventListener("input", updateSubmit);
      passwordInput.addEventListener("input", updateSubmit);

      const close = () => {
        if (deleting) return;
        window.clearInterval(countdown);
        dialog.remove();
        if (previousFocus && typeof previousFocus.focus === "function") previousFocus.focus({ preventScroll: true });
      };
      bindStackedDialogKeys(dialog, close);
      cancelButton.addEventListener("click", close);
      dialog.addEventListener("click", (event) => {
        if (event.target === dialog) close();
      });

      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        updateSubmit();
        if (submitButton.disabled) return;
        deleting = true;
        submitButton.disabled = true;
        cancelButton.disabled = true;
        submitButton.textContent = "Deleting...";
        showMessage(message, "");
        try {
          const response = await fetch(apiBaseUrl + "/users/me", {
            method: "DELETE",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify({ confirm_email: emailInput.value.trim(), current_password: passwordInput.value })
          });
          const payload = await response.json().catch(() => ({}));
          if (!response.ok) throw new Error(responseError(payload, "Could not delete your account."));
          clearDeletedAccountStorage(accountEmail);
          try {
            sessionStorage.setItem(FLASH_TOAST_STORAGE_KEY, "Your account and all of its data have been deleted.");
          } catch (error) {
            // The redirect still shows the signed-out home page.
          }
          setAuthUser(null);
          window.location.replace("home_page.html");
        } catch (error) {
          deleting = false;
          cancelButton.disabled = false;
          submitButton.textContent = "Delete my account";
          passwordInput.value = "";
          updateSubmit();
          showMessage(message, error.message || "Could not delete your account.", true);
          passwordInput.focus({ preventScroll: true });
        }
      });
      cancelButton.focus({ preventScroll: true });
    }

    if (openDeleteAccountButton) openDeleteAccountButton.addEventListener("click", openDeleteAccountDialog);

    function setUser(user) {
      hasAccount = Boolean(user);
      currentUser = user || null;
      updateHeaderAccount(currentUser, String(currentUser?.email || "") === avatarEmail ? avatarObjectUrl : null);
      updateEmailPinAvailability();
      const name = user ? String(user.full_name || "Your account") : "Guest";
      const email = user ? String(user.email || "") : "Sign in or create an account";
      if (modal) {
        const workspace = modal.querySelector(".account-workspace");
        if (workspace) workspace.classList.toggle("is-guest", !hasAccount);
        modal.querySelectorAll("[data-account-name]").forEach((element) => { element.textContent = name; });
        modal.querySelectorAll("[data-account-email]").forEach((element) => { element.textContent = email; });
        modal.querySelectorAll("[data-account-auth-only]").forEach((element) => { element.hidden = !hasAccount; });
        modal.querySelectorAll("[data-account-guest-only]").forEach((element) => { element.hidden = hasAccount; });
        const isAdmin = Boolean(user && user.is_admin);
        // Email, password and delete need an account; guests only see Display.
        securityCards.forEach((card) => { card.hidden = !hasAccount; });
        if (emailChangeCard) emailChangeCard.hidden = !hasAccount || isAdmin;
        if (deleteAccountCard) deleteAccountCard.hidden = !hasAccount || isAdmin;
        if (settingsTitle) settingsTitle.textContent = hasAccount ? "Preferences and security" : "Your preferences";
        if (settingsIntro) settingsIntro.textContent = hasAccount
          ? "Choose the language and colours, and manage your verified email and password."
          : "Choose the language and colours for this site.";
        if (adminEmailNote) adminEmailNote.hidden = !isAdmin;
        if (emailInfoNote) emailInfoNote.textContent = isAdmin ? "Administrator email is managed separately." : "Email changes need verification.";
        goButtons.forEach((button) => { if (button.dataset.accountGo === "settings") button.hidden = isAdmin; });
        if (isAdmin) clearSensitiveFields();
        if (email !== avatarEmail) {
          avatarEmail = email;
          refreshAvatar();
        } else if (!avatarObjectUrl) {
          renderAvatarInitials();
        }
      }
      if (!hasAccount) show(currentView === "settings" ? "settings" : "access");
      else if (hasAccount && currentView === "access") show("info");
    }

    if (nameForm) nameForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!currentUser) return;
      const fullName = nameInput.value.trim();
      if (fullName.length < 2 || fullName.length > 100) return showMessage(nameMessage, "Use a name between 2 and 100 characters.", true);
      const saveButton = nameForm.querySelector('button[type="submit"]');
      saveButton.disabled = true;
      showMessage(nameMessage, "Saving name...");
      try {
        const response = await fetch(apiBaseUrl + "/users/me", {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          credentials: "same-origin",
          body: JSON.stringify({ full_name: fullName })
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(responseError(payload, "Could not save your name."));
        if (payload.user) {
          setAuthUser(payload.user);
          nameInput.value = payload.user.full_name || fullName;
        }
        showMessage(nameMessage, "Name updated.");
      } catch (error) {
        showMessage(nameMessage, error.message || "Could not save your name.", true);
      } finally {
        saveButton.disabled = false;
      }
    });

    if (chooseAvatarButton && avatarInput) chooseAvatarButton.addEventListener("click", () => avatarInput.click());
    if (avatarInput) avatarInput.addEventListener("change", async () => {
      const file = avatarInput.files && avatarInput.files[0];
      if (!file || !currentUser) return;
      avatarInput.value = "";
      if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) return showMessage(avatarMessage, "Choose a JPG, PNG, or WebP image.", true);
      if (file.size > 10 * 1024 * 1024) return showMessage(avatarMessage, "Choose an image 10 MB or smaller.", true);
      if (chooseAvatarButton) chooseAvatarButton.disabled = true;
      try {
        showMessage(avatarMessage, "");
        const croppedPhoto = await openAvatarCropper(file);
        if (!croppedPhoto) return;
        showMessage(avatarMessage, "Uploading photo...");
        const formData = new FormData();
        formData.append("avatar", croppedPhoto, "avatar.jpg");
        const response = await fetch(apiBaseUrl + "/users/me/avatar", {
          method: "PUT",
          credentials: "same-origin",
          body: formData
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(responseError(payload, "Could not upload your photo."));
        await refreshAvatar();
        showMessage(avatarMessage, "Photo updated.");
      } catch (error) {
        showMessage(avatarMessage, error.message || "Could not upload your photo.", true);
      } finally {
        if (chooseAvatarButton) chooseAvatarButton.disabled = false;
      }
    });

    if (removeAvatarButton) removeAvatarButton.addEventListener("click", async () => {
      if (!currentUser) return;
      removeAvatarButton.disabled = true;
      showMessage(avatarMessage, "Removing photo...");
      try {
        const response = await fetch(apiBaseUrl + "/users/me/avatar", { method: "DELETE", credentials: "same-origin" });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(responseError(payload, "Could not remove your photo."));
        await refreshAvatar();
        showMessage(avatarMessage, "Photo removed.");
      } catch (error) {
        showMessage(avatarMessage, error.message || "Could not remove your photo.", true);
      } finally {
        removeAvatarButton.disabled = false;
      }
    });

    if (emailPinInput) emailPinInput.addEventListener("input", () => sanitizePinInput(emailPinInput, true));
    if (newEmailInput) newEmailInput.addEventListener("input", () => {
      if (emailPinInput) emailPinInput.value = "";
      updateEmailPinAvailability();
    });
    if (emailPasswordInput) emailPasswordInput.addEventListener("input", updateEmailPinAvailability);
    if (sendEmailPinButton) sendEmailPinButton.addEventListener("pin-cooldown-end", updateEmailPinAvailability);
    updateEmailPinAvailability();
    if (sendEmailPinButton) sendEmailPinButton.addEventListener("click", async () => {
      if (emailPinSending || isPinCoolingDown(sendEmailPinButton) || !currentUser || currentUser.is_admin) return;
      const newEmail = newEmailInput.value.trim().toLowerCase();
      const currentPassword = emailPasswordInput.value;
      if (!isValidEmail(newEmail) || !newEmailInput.checkValidity()) return showMessage(emailMessage, "Enter a valid new email address.", true);
      if (newEmail === String(currentUser.email || "").toLowerCase()) return showMessage(emailMessage, "Enter a different email address.", true);
      if (!currentPassword.trim()) return showMessage(emailMessage, "Enter your current password first.", true);
      emailPinSending = true;
      updateEmailPinAvailability();
      showMessage(emailMessage, "Sending a PIN to the new email...");
      try {
        const response = await fetch(apiBaseUrl + "/users/me/email-change/pin", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "same-origin",
          body: JSON.stringify({ new_email: newEmail, current_password: currentPassword })
        });
        const payload = await response.json().catch(() => ({}));
        if (response.status === 429) {
          const retryAfter = getPinRetryAfter(response, payload);
          startPinCooldown(sendEmailPinButton, retryAfter);
          throw new Error(responseError(payload, "Too many PIN requests.") +
            (retryAfter ? " Try again in " + formatPinWaitWords(retryAfter) + "." : ""));
        }
        if (!response.ok) throw new Error(responseError(payload, "Could not send the verification PIN."));
        const resendWait = Number(payload.resend_available_in_seconds) || 0;
        startPinCooldown(sendEmailPinButton, resendWait);
        const devPin = payload.dev_pin ? " Dev PIN: " + payload.dev_pin : "";
        const resendNote = resendWait ? " You can request another PIN in " + formatPinWaitWords(resendWait) + "." : "";
        showMessage(emailMessage, "PIN sent to " + newEmail + ". Enter it below to confirm the change." + resendNote + devPin);
      } catch (error) {
        showMessage(emailMessage, error.message || "Could not send the verification PIN.", true);
      } finally {
        emailPinSending = false;
        updateEmailPinAvailability();
      }
    });

    if (emailForm) emailForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!currentUser) return;
      const newEmail = newEmailInput.value.trim().toLowerCase();
      const currentPassword = emailPasswordInput.value;
      const verificationPin = emailPinInput.value.trim();
      if (!isValidEmail(newEmail) || !newEmailInput.checkValidity()) return showMessage(emailMessage, "Enter a valid new email address.", true);
      if (newEmail === String(currentUser.email || "").toLowerCase()) return showMessage(emailMessage, "Enter a different email address.", true);
      if (!currentPassword.trim()) return showMessage(emailMessage, "Enter your current password first.", true);
      if (!/^[0-9]{6}$/.test(verificationPin)) return showMessage(emailMessage, "Enter the 6-digit PIN sent to your new email.", true);
      const saveButton = emailForm.querySelector('button[type="submit"]');
      saveButton.disabled = true;
      showMessage(emailMessage, "Verifying your new email...");
      try {
        const response = await fetch(apiBaseUrl + "/users/me/email", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          credentials: "same-origin",
          body: JSON.stringify({ new_email: newEmail, current_password: currentPassword, verification_pin: verificationPin })
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(responseError(payload, "Could not change your email."));
        if (payload.user) setAuthUser(payload.user);
        const emailDisplay = modal.querySelector("#profileEmailInput");
        if (emailDisplay) emailDisplay.value = payload.user && payload.user.email ? payload.user.email : newEmail;
        newEmailInput.value = "";
        emailPasswordInput.value = "";
        emailPinInput.value = "";
        updateEmailPinAvailability();
        showMessage(emailMessage, "Email updated and verified.");
      } catch (error) {
        showMessage(emailMessage, error.message || "Could not change your email.", true);
      } finally {
        saveButton.disabled = false;
      }
    });

    buttons.forEach((button) => button.addEventListener("click", () => show(button.dataset.accountView)));
    goButtons.forEach((button) => button.addEventListener("click", () => {
      show(button.dataset.accountGo);
      if (button.dataset.accountGo === "settings" && newEmailInput) newEmailInput.focus({ preventScroll: true });
    }));
    if (modal) modal.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        const closeButton = modal.querySelector(".account-close");
        if (closeButton) closeButton.click();
        return;
      }
      if (event.key !== "Tab") return;
      const focusable = Array.from(modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([tabindex="-1"])'))
        .filter((element) => element.getClientRects().length && !element.closest('[aria-hidden="true"]'));
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !modal.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !modal.contains(document.activeElement))) {
        event.preventDefault();
        first.focus();
      }
    });
    return { show, setUser, clearSensitiveFields, refreshAvatar, getCurrentView: () => currentView };
  }

  function createHistoryModal(options) {
    const modal = options.modal;
    const list = options.list;
    const apiBaseUrl = options.apiBaseUrl || (window.location.protocol.startsWith("http") ? window.location.origin : "http://127.0.0.1:5000");
    let focusBeforeOpen = null;
    let renderVersion = 0;
    let serverAvailable = false;

    function showHistoryMessage(message, isError = false) {
      if (!list) return;
      const notice = document.createElement("p");
      notice.className = `mb-3 rounded-lg border px-3 py-2 text-sm ${isError ? "border-error/30 bg-error-container/40 text-error" : "border-outline-variant/60 bg-surface-container-lowest text-on-surface-variant"}`;
      notice.setAttribute("role", isError ? "alert" : "status");
      notice.textContent = translateUiText(message);
      list.prepend(notice);
    }

    function savedAnalysisId(item) {
      const id = Number(item && (item.analysis_id || (item.full && item.full.analysis_id)));
      return Number.isSafeInteger(id) && id > 0 ? id : null;
    }

    async function requestHistory(path, method = "GET") {
      const response = await fetch(apiBaseUrl + path, {
        method,
        credentials: "include",
        cache: "no-store"
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Unable to load history.");
      return payload;
    }

    function removeLocalHistoryItem(item) {
      const id = savedAnalysisId(item);
      saveHistory(loadHistory().filter((candidate) => id
        ? savedAnalysisId(candidate) !== id
        : candidate.history_key !== item.history_key && candidate.id !== item.id));
    }

    function close() {
      if (!modal) {
        return;
      }
      modal.classList.add("hidden");
      modal.setAttribute("aria-hidden", "true");
      document.body.classList.remove("overflow-hidden");
      if (focusBeforeOpen && document.contains(focusBeforeOpen)) {
        focusBeforeOpen.focus({ preventScroll: true });
      }
    }

    function displayItems(items, warning = "") {
      if (!list) {
        return;
      }
      list.innerHTML = "";
      if (options.clearButton) options.clearButton.disabled = items.length === 0;
      if (warning) showHistoryMessage(warning, true);

      if (!items.length) {
        const emptyState = document.createElement("div");
        emptyState.className = "p-4 rounded-lg border border-outline-variant/60 bg-surface-container-lowest";
        emptyState.innerHTML = `
          <div class="font-semibold text-primary">No past evaluations found.</div>
          <p class="mt-1 text-sm text-on-surface-variant">${escapeHtml(translateUiText(options.emptyDescription || "Open a sample evaluated resume to explore the complete analysis flow."))}</p>
          <button class="mt-3 px-4 py-2 rounded-lg bg-primary text-on-primary text-sm font-semibold" type="button">View Sample Evaluation</button>`;
        const sampleButton = emptyState.querySelector("button");
        if (sampleButton) {
          sampleButton.addEventListener("click", () => {
            if (typeof options.onEmptyAction === "function") {
              options.onEmptyAction();
            }
            close();
          });
        }
        list.appendChild(emptyState);
        return;
      }

      items.forEach((item) => {
        const element = document.createElement("div");
        element.className = "account-history-item p-3 rounded-lg border border-outline-variant/60 flex items-center justify-between";
        const storedDate = new Date(item.stored_at);
        const dateLabel = Number.isNaN(storedDate.getTime()) ? "" : storedDate.toLocaleString(language === "ms" ? "ms-MY" : "en-MY");
        element.innerHTML = `<div>
          <div class="font-semibold">${escapeHtml(item.uploaded_resume_name)} - ${escapeHtml(item.role || "Role")}</div>
          <div class="text-xs text-on-surface-variant">${escapeHtml(translateUiText("Score"))}: ${Number(item.matching_percentage || 0).toFixed(0)}/100${dateLabel ? ` | ${escapeHtml(dateLabel)}` : ""}</div>
        </div>
        <div class="flex gap-2">
          <button class="viewHistoryBtn px-3 py-1 rounded-lg bg-primary text-on-primary text-sm" type="button">View</button>
          <button class="deleteHistoryBtn px-3 py-1 rounded-lg bg-surface-container-low text-primary text-sm" type="button">Delete</button>
        </div>`;

        element.querySelector(".viewHistoryBtn").addEventListener("click", async (event) => {
          const button = event.currentTarget;
          button.disabled = true;
          try {
            let selected = item;
            const id = savedAnalysisId(item);
            if (id && serverAvailable) {
              const payload = await requestHistory("/analyses/" + id);
              if (!payload.analysis || typeof payload.analysis !== "object") throw new Error("Could not open this saved report.");
              selected = { ...item, full: payload.analysis };
            } else if (!item.full) {
              throw new Error("Could not open this saved report.");
            }
            if (typeof options.onView === "function") options.onView(selected);
            close();
          } catch (error) {
            showHistoryMessage("Could not open this saved report.", true);
            button.disabled = false;
          }
        });
        element.querySelector(".deleteHistoryBtn").addEventListener("click", async (event) => {
          const id = savedAnalysisId(item);
          if (id && !window.confirm(translateUiText("Delete this report from your account?"))) return;
          const button = event.currentTarget;
          button.disabled = true;
          try {
            if (id) await requestHistory("/analyses/" + id, "DELETE");
            removeLocalHistoryItem(item);
            // Deleting the latest report also removes it from "Your report".
            forgetLatestReport({ analysisId: id, historyKey: item.history_key });
            render();
          } catch (error) {
            showHistoryMessage("Could not delete this report.", true);
            button.disabled = false;
          }
        });
        list.appendChild(element);
      });
    }

    async function render() {
      if (!list) return;
      const version = ++renderVersion;
      const localItems = dedupeHistoryItems(loadHistory());
      saveHistory(localItems.slice(0, 50));
      list.innerHTML = "";
      showHistoryMessage("Loading saved reports...");
      if (options.clearButton) options.clearButton.disabled = true;
      try {
        const payload = await requestHistory("/analyses");
        if (version !== renderVersion) return;
        serverAvailable = true;
        const serverItems = (Array.isArray(payload.analyses) ? payload.analyses : []).map((row) => ({
          id: row.id,
          analysis_id: row.id,
          uploaded_resume_name: row.uploaded_resume_name || "resume.pdf",
          role: row.target_role || "",
          matching_percentage: row.matching_percentage,
          stored_at: row.created_at,
          history_key: "analysis-id:" + row.id,
          is_server: true
        }));
        const unsavedLocalItems = localItems.filter((item) => !savedAnalysisId(item) || item.full?.history_saved === false);
        const items = dedupeHistoryItems([...serverItems, ...unsavedLocalItems])
          .sort((a, b) => (Date.parse(b.stored_at) || 0) - (Date.parse(a.stored_at) || 0));
        displayItems(items);
      } catch (error) {
        if (version !== renderVersion) return;
        serverAvailable = false;
        displayItems(localItems, "Could not load saved reports. Showing reports on this device.");
      }
    }

    function open() {
      if (!modal) {
        return;
      }
      focusBeforeOpen = document.activeElement;
      render();
      modal.classList.remove("hidden");
      modal.setAttribute("aria-hidden", "false");
      document.body.classList.add("overflow-hidden");
      if (options.closeButton) options.closeButton.focus({ preventScroll: true });
    }

    if (options.openButton) options.openButton.addEventListener("click", open);
    if (options.backdrop) options.backdrop.addEventListener("click", close);
    if (options.closeButton) options.closeButton.addEventListener("click", close);
    if (options.doneButton) options.doneButton.addEventListener("click", close);
    if (options.clearButton) {
      options.clearButton.addEventListener("click", async () => {
        if (!window.confirm(translateUiText("Clear all saved reports from this account and device?"))) return;
        options.clearButton.disabled = true;
        try {
          await requestHistory("/analyses", "DELETE");
          saveHistory([]);
          // The latest report is one of the cleared reports, so forget it too.
          forgetLatestReport();
          render();
        } catch (error) {
          showHistoryMessage("Could not clear saved reports.", true);
          options.clearButton.disabled = false;
        }
      });
    }

    return { open, close, render };
  }

  window.CareerNavigatorCommon = {
    getAuthUser,
    hasCurrentUserReport,
    setAuthUser,
    syncAuthUserFromServer,
    isAuthSessionVerified: () => authSessionVerified,
    getPasswordValidationMessage,
    isValidEmail,
    sanitizePinInput,
    escapeHtml,
    getToastMessage,
    showToast,
    requestAuthPin,
    isPinCoolingDown,
    attachPinStatus,
    clearPinStatus,
    clearProfileSensitiveFields,
    populateProfileForm,
    setModalOpen,
    createSampleAnalysis,
    writeSampleAnalysisForDemo,
    getHistoryKey,
    loadHistory,
    saveHistory,
    getAnalysisHistoryKey,
    dedupeHistoryItems,
    saveAnalysisToHistory,
    createAccountWorkspace,
    createHistoryModal,
    setLanguage,
    getLanguage: () => language,
    translateUiText
  };

  document.addEventListener("DOMContentLoaded", () => {
    initializeHeaderAccountControls();
    initializeHeaderMenu();
    setLanguage(language);
    if (!document.body || typeof MutationObserver === "undefined") return;
    const pending = new Set();
    let scheduled = false;
    const flush = () => {
      scheduled = false;
      if (language !== "ms") { pending.clear(); return; }
      pending.forEach((node) => translateNode(node));
      pending.clear();
    };
    const observer = new MutationObserver((mutations) => {
      if (language !== "ms") return;
      mutations.forEach((mutation) => {
        if (mutation.type === "childList") {
          mutation.addedNodes.forEach((node) => pending.add(node));
        } else {
          pending.add(mutation.target);
        }
      });
      if (!scheduled) {
        scheduled = true;
        queueMicrotask(flush);
      }
    });
    observer.observe(document.body, {
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: ["placeholder", "title", "aria-label"],
      subtree: true
    });
    window.addEventListener("storage", (event) => {
      if (event.key === LANGUAGE_KEY) setLanguage(event.newValue);
      if (event.key === THEME_KEY) setTheme(event.newValue);
    });
  });

  document.addEventListener("DOMContentLoaded", () => {
    const passwordInput = document.getElementById("loginPasswordInput");
    const emailInput = document.getElementById("loginEmailInput");
    const authMessage = document.getElementById("authMessage");
    const clearStaleLoginError = () => {
      if (!authMessage || !authMessage.classList.contains("text-error")) return;
      authMessage.textContent = "";
      authMessage.classList.add("hidden");
    };
    if (passwordInput) passwordInput.addEventListener("input", clearStaleLoginError);
    if (emailInput) emailInput.addEventListener("input", clearStaleLoginError);
  });

  document.addEventListener("DOMContentLoaded", () => {
    const rules = {
      length: (value) => value.length >= 8,
      letter: (value) => /[A-Za-z]/.test(value),
      number: (value) => /\d/.test(value),
      symbol: (value) => /[^A-Za-z0-9]/.test(value)
    };
    const makeFeedback = (input) => {
      const prefix = input.id;
      const feedback = document.createElement("div");
      feedback.id = `${prefix}Feedback`;
      feedback.className = "account-password-feedback auth-password-feedback";
      feedback.dataset.level = "empty";
      feedback.innerHTML = `<div class="account-password-feedback-head"><span>Password strength</span><strong id="${prefix}StrengthLabel" role="status" aria-live="polite">Start typing</strong></div>
        <div class="account-password-meter" id="${prefix}Meter" role="meter" aria-label="Password strength" aria-valuemin="0" aria-valuemax="5" aria-valuenow="0" aria-valuetext="Start typing"><span></span></div>
        <ul class="account-password-requirements" id="${prefix}Requirements"><li data-password-rule="length">8 or more characters</li><li data-password-rule="letter">A letter</li><li data-password-rule="number">A number</li><li data-password-rule="symbol">A symbol</li></ul>
        <p class="account-password-note">Strength is an estimate. Avoid names and common passwords.</p>`;
      input.insertAdjacentElement("afterend", feedback);
      const describedBy = new Set((input.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
      describedBy.add(`${prefix}StrengthLabel`);
      describedBy.add(`${prefix}Requirements`);
      input.setAttribute("aria-describedby", Array.from(describedBy).join(" "));
      return feedback;
    };

    ["profilePasswordInput", "registerPasswordInput", "resetPasswordInput"].forEach((inputId) => {
      const input = document.getElementById(inputId);
      if (!input) return;
      const feedback = document.getElementById(inputId === "profilePasswordInput" ? "profilePasswordFeedback" : `${inputId}Feedback`) || makeFeedback(input);
      const label = feedback.querySelector(".account-password-feedback-head strong");
      const meter = feedback.querySelector(".account-password-meter");
      const meterFill = meter?.querySelector("span");
      if (!label || !meterFill) return;

      const updateStrength = () => {
        const value = input.value;
        let metCount = 0;
        feedback.querySelectorAll("[data-password-rule]").forEach((item) => {
          if (item.dataset.passwordRule === "length") {
            item.textContent = value && value.length < 8 ? `${value.length} of 8 characters` : "8 or more characters";
          }
          const met = Boolean(rules[item.dataset.passwordRule]?.(value));
          if (met) metCount++;
          item.classList.toggle("is-met", met);
          item.setAttribute("aria-label", `${met ? "Met" : "Needed"}: ${item.textContent.trim()}`);
        });
        const valid = !getPasswordValidationMessage(value);
        const score = metCount + (valid && value.length >= 12 ? 1 : 0);
        const level = !value ? "empty" : score <= 2 ? "weak" : score === 3 ? "developing" : score === 4 ? "good" : "strong";
        const strengthText = { empty: "Start typing", weak: "Weak", developing: "Developing", good: "Good", strong: "Strong" }[level];
        feedback.dataset.level = level;
        label.textContent = strengthText;
        meter.setAttribute("aria-valuenow", String(score));
        meter.setAttribute("aria-valuetext", value ? `${strengthText}. ${metCount} of 4 requirements met.` : "Start typing");
        meterFill.style.width = `${score * 20}%`;
        if (value) input.setAttribute("aria-invalid", String(!valid));
        else input.removeAttribute("aria-invalid");
      };
      input.addEventListener("input", updateStrength);
      input.form?.addEventListener("reset", () => setTimeout(updateStrength, 0));
      if (input.form) {
        new MutationObserver(updateStrength).observe(input.form, { attributes: true, attributeFilter: ["class"] });
      }
      updateStrength();
    });
  });

  // Use one visibility control for each password field across account dialogs.
  // Run after password feedback is inserted so its panel stays outside the input wrap.
  document.addEventListener("DOMContentLoaded", () => {
    const eyeIcon = `<svg viewBox="0 0 24 24" aria-hidden="true"><g class="auth-eye-on"><path d="M2.5 12s3.5-5.5 9.5-5.5 9.5 5.5 9.5 5.5-3.5 5.5-9.5 5.5S2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="2.5"/></g><g class="auth-eye-off"><path d="M3 3 21 21M9.9 6.7A10 10 0 0 1 12 6.5c6 0 9.5 5.5 9.5 5.5a14 14 0 0 1-3.1 3.4M6.2 8.2C3.8 9.8 2.5 12 2.5 12s3.5 5.5 9.5 5.5c1.1 0 2.2-.2 3.1-.5"/></g></svg>`;
    document.querySelectorAll("#authModal input[type='password'], #profileModal input[type='password']").forEach((input) => {
      let wrap = input.closest(".auth-password-wrap");
      if (!wrap) {
        wrap = document.createElement("div");
        wrap.className = "auth-password-wrap";
        input.parentNode.insertBefore(wrap, input);
        wrap.appendChild(input);
      }
      let button = wrap.querySelector(".auth-password-toggle");
      if (!button) {
        button = document.createElement("button");
        button.className = "auth-password-toggle";
        button.type = "button";
        wrap.appendChild(button);
      }
      button.innerHTML = eyeIcon;
      button.setAttribute("aria-controls", input.id);
      const setVisible = (visible) => {
        input.type = visible ? "text" : "password";
        button.setAttribute("aria-label", visible ? "Hide password" : "Show password");
        button.setAttribute("aria-pressed", String(visible));
      };
      setVisible(false);
      button.addEventListener("click", () => {
        setVisible(input.type === "password");
        input.focus({ preventScroll: true });
      });

      const modal = input.closest("#authModal, #profileModal");
      const form = input.closest("form");
      const panel = input.closest("[data-account-panel]");
      const hideWhenClosed = () => {
        if (modal?.classList.contains("hidden") || form?.classList.contains("hidden") || panel?.hidden) setVisible(false);
      };
      if (modal) new MutationObserver(hideWhenClosed).observe(modal, { attributes: true, attributeFilter: ["class"] });
      if (form) {
        new MutationObserver(hideWhenClosed).observe(form, { attributes: true, attributeFilter: ["class"] });
        form.addEventListener("reset", () => setVisible(false));
      }
      if (panel) new MutationObserver(hideWhenClosed).observe(panel, { attributes: true, attributeFilter: ["hidden"] });
    });
  });

  // Keep keyboard focus inside the dialog currently shown on any app page.
  document.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || (event.key !== "Escape" && event.key !== "Tab")) return;
    const dialogs = Array.from(document.querySelectorAll('[role="dialog"][aria-hidden="false"]'));
    const dialog = dialogs[dialogs.length - 1];
    if (!dialog || dialog.classList.contains("hidden")) return;
    if (event.key === "Escape") {
      const closeButton = dialog.querySelector('button[id^="close"]');
      if (closeButton) {
        event.preventDefault();
        closeButton.click();
      }
      return;
    }
    const focusable = Array.from(dialog.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'))
      .filter((item) => item.getClientRects().length && !item.closest('[aria-hidden="true"]'));
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) {
      event.preventDefault();
      first.focus();
    }
  });

  // Start reconciliation as early as possible. Pages also listen for the
  // change event so their controls update when the request finishes.
  syncAuthUserFromServer();
})();

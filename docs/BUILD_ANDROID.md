# Build Guide — Standalone Signed `AttendanceApp.apk`

Produces a release-signed Android APK for internal sideloading. No Google Play Store and no
Google Mobile Services (GMS) dependency — the app uses Expo bare with `expo-location`,
`expo-camera`, `expo-sqlite`, and `expo-secure-store`, none of which require GMS.

All commands run from the `mobile/` directory unless noted.

---

## 0. Prerequisites

- Node.js 18+ and npm
- JDK 17 (`java -version`)
- Android SDK + platform-tools (Android Studio, or the command-line tools). Set:
  ```bash
  export ANDROID_HOME=$HOME/Android/Sdk
  export PATH=$PATH:$ANDROID_HOME/platform-tools:$ANDROID_HOME/tools
  ```

---

## 1. Install dependencies and generate native Android project

```bash
cd mobile
npm install

# Generate the android/ project from app.json (Expo prebuild).
npx expo prebuild --platform android --clean
```

This creates `mobile/android/` with the Gradle project, the package id
`my.trinitytech.presenz`, and the CAMERA + ACCESS_FINE_LOCATION permissions from `app.json`.

---

## 2. Create a release keystore (one time)

Keep this file and its passwords safe — you need the **same** keystore to ship updates.

```bash
keytool -genkeypair -v \
  -keystore presenz-release.keystore \
  -alias presenz \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -storepass 'CHANGE_ME_STORE_PASS' \
  -keypass   'CHANGE_ME_KEY_PASS' \
  -dname "CN=Trinity Technologies, OU=IT, O=Trinity Technologies Sdn Bhd, L=Kuala Lumpur, C=MY"
```

Store it outside the repo (it is gitignored). A common location:
```bash
mkdir -p ~/keystores
mv presenz-release.keystore ~/keystores/
```

---

## 3. Wire the keystore into Gradle

Create `mobile/android/gradle.properties` additions (do NOT commit real passwords):

```properties
PRESENZ_UPLOAD_STORE_FILE=/home/youruser/keystores/presenz-release.keystore
PRESENZ_UPLOAD_KEY_ALIAS=presenz
PRESENZ_UPLOAD_STORE_PASSWORD=CHANGE_ME_STORE_PASS
PRESENZ_UPLOAD_KEY_PASSWORD=CHANGE_ME_KEY_PASS
```

In `mobile/android/app/build.gradle`, add a release signing config inside `android { ... }`:

```gradle
signingConfigs {
    release {
        if (project.hasProperty('PRESENZ_UPLOAD_STORE_FILE')) {
            storeFile file(PRESENZ_UPLOAD_STORE_FILE)
            storePassword PRESENZ_UPLOAD_STORE_PASSWORD
            keyAlias PRESENZ_UPLOAD_KEY_ALIAS
            keyPassword PRESENZ_UPLOAD_KEY_PASSWORD
        }
    }
}

buildTypes {
    release {
        signingConfig signingConfigs.release
        minifyEnabled true
        shrinkResources true
        proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
    }
}
```

---

## 4. Build the signed release APK

Point the app at your VPS API at bundle time, then build:

```bash
export EXPO_PUBLIC_API_BASE_URL=https://api.presenz.example.com

cd android
./gradlew assembleRelease
```

Output:
```
mobile/android/app/build/outputs/apk/release/app-release.apk
```

Rename it for distribution:
```bash
cp app/build/outputs/apk/release/app-release.apk ../../AttendanceApp.apk
```

Verify the signature:
```bash
$ANDROID_HOME/build-tools/<version>/apksigner verify --verbose ../../AttendanceApp.apk
```

> A single universal APK is produced (suitable for sideloading across devices). To shrink
> size you can enable ABI splits in Gradle, but a universal APK is simplest for internal
> distribution.

---

## 5. Distribute internally

Upload `AttendanceApp.apk` to your managed internal channel (enterprise cloud storage link or
a Firebase App Distribution tester group). No Play Store listing is involved.

---

## 6. End-user installation (Android)

1. Download `AttendanceApp.apk` from the internal distribution link onto the device.
2. **Settings → Security / Apps → Special app access → Install unknown apps** → select the
   browser or file manager used for the download → enable **Allow from this source**.
3. Open the downloaded `AttendanceApp.apk` in the file manager and tap **Install**.
4. Launch the app, grant **Camera** and **Precise Location (While using the app)** when
   prompted, and sign in with your Trinity Technologies credentials.

---

## Troubleshooting

- **`SDK location not found`** — set `ANDROID_HOME` (step 0) or create
  `mobile/android/local.properties` with `sdk.dir=/path/to/Android/Sdk`.
- **App can't reach the API** — confirm `EXPO_PUBLIC_API_BASE_URL` was exported in the shell
  that ran `assembleRelease`, and that the VPS is reachable over HTTPS.
- **Location/Camera denied** — re-grant under the device app settings; precise location must
  be enabled for the geofence check.

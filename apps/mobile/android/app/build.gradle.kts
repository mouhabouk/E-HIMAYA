import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Phase A (addition 3, in-place upgrade): every published APK is signed with the same release key, so a new build
// installs over the old one and keeps its data. The key stays out of the repository: android/key.properties
// (storeFile, storePassword, keyAlias, keyPassword) is written by the release machine. Without it, release builds
// fall back to the debug key (local `flutter run --release` only; such an APK must never be published).
val releaseKeyFile = rootProject.file("key.properties")
val releaseKey = Properties().apply {
    if (releaseKeyFile.exists()) FileInputStream(releaseKeyFile).use { load(it) }
}

android {
    // The code namespace (Kotlin package, `tn.ehimaya.app/device` channel) stays as it is; the citizen app's
    // installed id is `tn.ehimaya.citoyen` (Yamen, 2026-12-07), set below.
    namespace = "tn.ehimaya.app"
    // flutter_local_notifications 23 and androidx.core 1.19 compile against Android API 37 (targetSdk unchanged).
    compileSdk = 37
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
        // flutter_local_notifications (alert channel, phase 5) uses java.time on older Android.
        isCoreLibraryDesugaringEnabled = true
    }

    defaultConfig {
        applicationId = "tn.ehimaya.citoyen"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        // Support floor: Android 7.0 (API 24). flutter_secure_storage 11 needs at least API 23.
        minSdk = 24
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    // Phase P4d (design-staff §9.5): two apps from one code base. `citizen` is the public app
    // (`flutter build apk --flavor citizen`, lib/main.dart); `staff` is the field app of the team
    // leaders and inspectors (`flutter build apk --flavor staff -t lib/main_staff.dart`), installed
    // next to it under its own id and name, and allowed to open a mission over the lock screen;
    // `partners` is the partner bodies' app («ء-حماية شريك», tn.ehimaya.partners).
    flavorDimensions += "app"
    productFlavors {
        create("citizen") {
            dimension = "app"
            applicationId = "tn.ehimaya.citoyen"
            // Redirect scheme of the Keycloak login (flutter_appauth): tn.ehimaya.citoyen:/oauth2redirect
            manifestPlaceholders["appAuthRedirectScheme"] = "tn.ehimaya.citoyen"
            manifestPlaceholders["showWhenLocked"] = "false"
        }
        create("staff") {
            dimension = "app"
            applicationId = "tn.ehimaya.staff"
            // The staff app signs in through the browser (device grant); the scheme stays its own.
            manifestPlaceholders["appAuthRedirectScheme"] = "tn.ehimaya.staff"
            // A mission rings full screen on a locked phone; the app's own PIN still guards it.
            manifestPlaceholders["showWhenLocked"] = "true"
        }
        // «ء-حماية شريك» (PTN-V, phase 1): the partner body's own app (`flutter build apk --flavor partners
        // -t lib/main_partners.dart`): the same /body account and screens as the body's window of the staff
        // app, in four tabs, installed under its own id; a request rings over the lock screen like a mission.
        create("partners") {
            dimension = "app"
            applicationId = "tn.ehimaya.partners"
            manifestPlaceholders["appAuthRedirectScheme"] = "tn.ehimaya.partners"
            manifestPlaceholders["showWhenLocked"] = "true"
        }
    }

    signingConfigs {
        if (releaseKeyFile.exists()) {
            create("release") {
                storeFile = file(releaseKey.getProperty("storeFile"))
                storePassword = releaseKey.getProperty("storePassword")
                keyAlias = releaseKey.getProperty("keyAlias")
                keyPassword = releaseKey.getProperty("keyPassword")
            }
        }
    }

    // On-premises servers (Yamen 2026-12-07): a platform installed inside an organisation signs its addresses with the
    // organisation's own certificate authority. EHIMAYA_TRUST_USER_CA=true at build time makes the release accept the
    // authorities installed on the phone (src/onprem); without it, Android's own authorities alone, as before.
    if (System.getenv("EHIMAYA_TRUST_USER_CA") == "true") {
        sourceSets.getByName("release") {
            manifest.srcFile("src/onprem/AndroidManifest.xml")
            res.srcDir("src/onprem/res")
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

dependencies {
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.4")
}

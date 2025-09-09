// android/app/build.gradle.kts

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("dev.flutter.flutter-gradle-plugin")
    id("com.google.gms.google-services")   // ต้องมีเพื่ออ่าน google-services.json
}

flutter {
    source = "../.."
}

android {
    namespace = "th.ac.rmutto.tqf.app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = "27.0.12077973"

    defaultConfig {
        applicationId = "th.ac.rmutto.tqf.app"
        minSdk = 23
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    packaging {
        resources {
            excludes += listOf(
                "META-INF/DEPENDENCIES", "META-INF/DEPENDENCIES.txt",
                "META-INF/LICENSE", "META-INF/LICENSE.txt",
                "META-INF/NOTICE", "META-INF/NOTICE.txt",
                "META-INF/ASL2.0", "META-INF/AL2.0",
                "META-INF/LGPL2.1", "META-INF/INDEX.LIST"
            )
            pickFirsts += listOf("META-INF/io.netty.versions.properties")
        }
    }
}

// ⬇️ ข้อสังเกต: ถ้าเป็น Flutter + FlutterFire ปกติ **ไม่ต้อง** ใส่ Firebase deps เองที่นี่
dependencies {
    // ปล่อยว่างได้ ถ้าใช้แพ็กเกจ Dart (firebase_core, firebase_auth ฯลฯ)
}

// android/app/build.gradle.kts

plugins {
    id("com.android.application")
    id("kotlin-android")
    // Flutter Gradle plugin (ถูกประกาศใน settings.gradle.kts แล้ว)
    id("dev.flutter.flutter-gradle-plugin")
}

// บอกตำแหน่งโค้ด Flutter (มาตรฐานของ template ใหม่)
flutter {
    source = "../.."
}

android {
    // ❗ แก้ให้ตรง package ของคุณ (ดูจาก AndroidManifest.xml)
    namespace = "com.example.tqf"
    compileSdk = 34

    defaultConfig {
        // ❗ แก้ให้ตรง package ของคุณ
        applicationId = "com.example.tqf"
        minSdk = 21
        targetSdk = 34

        versionCode = 1
        versionName = "1.0"
    }

    // ใช้ JDK 17
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }

    // ✅ กันไฟล์ META-INF ซ้ำที่ทำให้ล้มตอน :app:mergeDebugJavaResource
    packaging {
        resources {
            excludes += listOf(
                "META-INF/DEPENDENCIES",
                "META-INF/DEPENDENCIES.txt",
                "META-INF/LICENSE",
                "META-INF/LICENSE.txt",
                "META-INF/NOTICE",
                "META-INF/NOTICE.txt",
                "META-INF/ASL2.0",
                "META-INF/AL2.0",
                "META-INF/LGPL2.1",
                "META-INF/INDEX.LIST"
            )
            // บางไลบรารี (เช่น netty) อาจมีไฟล์นี้ซ้ำ
            pickFirsts += listOf(
                "META-INF/io.netty.versions.properties"
            )
        }
    }

    buildTypes {
        release {
            // ปรับแต่งตามต้องการ (ถ้าเปิด R8/Proguard ค่อยเพิ่มไฟล์ rules)
            isMinifyEnabled = false
        }
        debug {
            // ค่าดีบักตามปกติ
        }
    }
}

// ปกติ Flutter จะจัดการ dependencies โมดูลแอปให้แล้ว
dependencies {
    // ใส่ของคุณเพิ่มได้ถ้าจำเป็น
    // implementation("...")
}

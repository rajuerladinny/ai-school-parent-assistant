# School Pilot for Android

This online Android WebView shell opens the fictional pilot only. Requires Android 8 or later, Android SDK 35, Gradle 8.11.1 and JDK 17. Build with gradle :app:assembleDebug :app:bundleRelease :app:lintDebug from this folder. Use a current Android System WebView.

The CI debug APK is for testing only. The release bundle is unsigned. No signing material is in this repository. Browser notifications, voice capture, file selection, printing and background delivery are outside the Android shell. Use Excel paste for imports. No GPS permission is requested.

Before release verify on physical devices, test keyboard insets, offline retry, sign-in, sign-out, backgrounding and accessibility. Confirm application ID and store ownership before signing. Review student privacy, data safety, age audience and store policies with the school. Do not publish this rehearsal.
The repository permits checkout and Python setup actions only. The workflow uses the runner JDK and Gradle and verifies both outputs locally on the runner. No binary is uploaded.

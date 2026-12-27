plugins {
 id("com.android.application") version "9.2.1"

 id("com.google.devtools.ksp") version "2.3.4"
}
android {
 namespace="ai.datasurvive.mood"
 compileSdk=35
 defaultConfig {
   minSdk=30
   testInstrumentationRunner="androidx.test.runner.AndroidJUnitRunner"
 }
 sourceSets["androidTest"].assets.srcDir("schemas")
 sourceSets["main"].kotlin.srcDir("src/v"+(project.findProperty("dbVersion") ?: "5"))
}
ksp { arg("room.schemaLocation", "$projectDir/schemas") }
dependencies {
 implementation("androidx.room:room-runtime:2.6.1")
 ksp("androidx.room:room-compiler:2.6.1")
 androidTestImplementation("androidx.room:room-testing:2.6.1")
 androidTestImplementation("androidx.test.ext:junit:1.2.1")
 androidTestImplementation("androidx.test:runner:1.6.2")
}





pluginManagement { resolutionStrategy { eachPlugin { if(requested.id.id=="com.google.devtools.ksp") useModule("com.google.devtools.ksp:symbol-processing-gradle-plugin:2.3.4")
 if(requested.id.id=="com.android.application") useModule("com.android.tools.build:gradle:9.2.1") } }
 repositories { System.getenv("DS_LOCAL_MAVEN")?.let { maven { url=uri(it) }
 exclusiveContent { forRepository { maven { url=uri(System.getenv("DS_LOCAL_MAVEN")) } }; filter { includeVersion("org.jetbrains.kotlinx","kotlinx-coroutines-core-jvm","1.6.4") } } }
 google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { System.getenv("DS_LOCAL_MAVEN")?.let { maven { url=uri(it) }
 exclusiveContent { forRepository { maven { url=uri(System.getenv("DS_LOCAL_MAVEN")) } }; filter { includeVersion("org.jetbrains.kotlinx","kotlinx-coroutines-core-jvm","1.6.4") } } }
 google(); mavenCentral() } }






package com.pantelisstampoulis.plugin

import com.pantelisstampoulis.utils.libs
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.tasks.testing.Test
import org.gradle.kotlin.dsl.dependencies
import org.gradle.kotlin.dsl.withType

class KonsistPlugin : Plugin<Project> {

    override fun apply(target: Project) {
        with(target) {
            dependencies {
                add("testImplementation", libs.findLibrary("kotlin.test").get())
                add("testImplementation", libs.findLibrary("konsist").get())
            }

            // Konsist reads every module's sources from disk, which Gradle cannot see as inputs.
            // Without this, a change in another module leaves the tests UP-TO-DATE or FROM-CACHE,
            // and a violation passes because nothing ran.
            tasks.withType<Test>().configureEach {
                outputs.upToDateWhen { false }
                outputs.doNotCacheIf("Konsist reads sources outside this module") { true }
            }
        }
    }
}

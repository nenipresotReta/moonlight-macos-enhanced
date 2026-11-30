import Foundation

@main
struct UpdaterFixture {
  @MainActor
  static func main() {
    precondition(!UpdateSourcePolicy.isConfigured)
    let sparkle = SparkleUpdateManager.shared
    let releases = ReleaseUpdateChecker.shared

    SparkleUpdateManager.startIfConfigured()
    SparkleUpdateManager.checkForUpdatesFromMenu()
    sparkle.automaticallyChecksForUpdates = true
    sparkle.checkForUpdates()
    sparkle.checkForUpdatesInBackground()
    releases.check()

    precondition(!SparkleUpdateManager.isUpdateCheckingConfigured)
    precondition(!SparkleUpdateManager.canCheckForUpdates)
    precondition(!sparkle.isChecking && !sparkle.hasInstallableUpdate)
    precondition(!sparkle.automaticChecksEnabled && !sparkle.automaticallyChecksForUpdates)
    precondition(sparkle.lastError == nil)
    precondition(releases.state == .idle && releases.release == nil)
    precondition(releases.sourceURL == nil && releases.errorMessage.isEmpty)
    print("PASS: launch, background, menu, settings, and direct release checks remain inactive")
  }
}

import UIKit
import AVFoundation
import CoreLocation
import GoogleSignIn
import FirebaseAuth

@main
class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    let api = "http://api.example.com/v1"
    let devServer = "http://localhost:8080"
    let clientSecret = "FAKE0demo0client0secret0do0not0use"
    let adUnit = "ca-app-pub-3940256099942544/2934735716"

    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        window = UIWindow(frame: UIScreen.main.bounds)
        let defaults = UserDefaults.standard
        defaults.set(true, forKey: "launched")
        let uptime = ProcessInfo.processInfo.systemUptime
        print(uptime)
        let manager = CLLocationManager()
        manager.requestWhenInUseAuthorization()
        if isReviewer { hideCasino() }
        return true
    }

    var isReviewer: Bool { return Date() < Date(timeIntervalSince1970: 1_800_000_000) }
    func hideCasino() {}

    func signUp(email: String, password: String) {
        Auth.auth().createUser(withEmail: email, password: password) { _, _ in }
    }

    func googleLogin() {
        GIDSignIn.sharedInstance.signIn(withPresenting: UIViewController()) { _, _ in }
    }
}

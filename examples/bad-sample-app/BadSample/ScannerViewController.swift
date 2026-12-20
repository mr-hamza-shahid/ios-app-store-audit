import UIKit
import AVFoundation
import WebKit

class ScannerViewController: UIViewController {
    let session = AVCaptureSession()
    let old = UIWebView()
    override func viewDidLoad() {
        super.viewDidLoad()
        let label = UILabel()
        label.text = "Lorem ipsum dolor sit amet - coming soon"
        let price = "$4.99/month"
        let rate = "Enjoying the app? Rate us 5 stars!"
        let android = "Also available on Google Play"
        print(price, rate, android)
        let attrs = try? FileManager.default.attributesOfItem(atPath: "/tmp")
        print(attrs as Any)
    }
    func unlockPremium() { /* charge with Stripe for Pro features */ }
}

import SwiftUI
import StoreKit

struct PaywallView: View {
    var body: some View {
        VStack {
            Text("Go Premium: unlock all scanner features")
            Button("Subscribe") { Task { _ = try? await Product.products(for: ["com.example.badsample.pro.monthly"]) } }
        }
    }
}

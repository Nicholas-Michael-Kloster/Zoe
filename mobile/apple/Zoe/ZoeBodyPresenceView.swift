import Foundation
import SwiftUI
import UIKit
import WebKit

// MARK: - Shared ZoePresenceState Contract (mirrors ZoePresenceState.java & window.ZoeBodyBridge)

public struct ZoePresenceRoi: Codable, Equatable {
    public var cx: Double
    public var cy: Double
    public var w: Double
    public var h: Double

    public init(cx: Double = 0.5, cy: Double = 0.5, w: Double = 0.35, h: Double = 0.35) {
        self.cx = cx
        self.cy = cy
        self.w = w
        self.h = h
    }

    public func sanitized() -> ZoePresenceRoi {
        ZoePresenceRoi(
            cx: ZoePresenceState.clamp(cx, min: 0.0, max: 1.0, fallback: 0.5),
            cy: ZoePresenceState.clamp(cy, min: 0.0, max: 1.0, fallback: 0.5),
            w: ZoePresenceState.clamp(w, min: 0.05, max: 1.0, fallback: 0.35),
            h: ZoePresenceState.clamp(h, min: 0.05, max: 1.0, fallback: 0.35)
        )
    }
}

public struct ZoePresenceState: Codable, Equatable {
    public static let advisoryOnly = true
    public static let clinicalActionAuthorized = false
    public static let cureClaim = false
    public static let wetLabValidationRequired = true
    public static let sentienceClaimed = false
    public static let zoeCloneClaimed = false
    public static let l5AgiQualified = false

    public var gazeX: Double
    public var gazeY: Double
    public var headYawDeg: Double
    public var headPitchDeg: Double
    public var headRollDeg: Double
    public var emotion: String
    public var smileWeight: Double
    public var browRaise: Double
    public var blinkOverride: Double
    public var voiceEnergy: Double
    public var breathRateHz: Double
    public var roi: ZoePresenceRoi
    public var hazardAlertActive: Bool
    public var activeSisterKey: String
    public var horizonLevel: Bool
    public var stabilityScore: Double
    public var backdropMode: String
    public var focalLengthMm: Int
    public var presenceMode: Bool

    public static let allowedEmotions: Set<String> = ["calm", "curious", "warm", "attentive", "caution"]
    public static let allowedBackdrops: Set<String> = ["studio", "vellum", "transparent"]

    public init(
        gazeX: Double = 0.0,
        gazeY: Double = 0.0,
        headYawDeg: Double = 0.0,
        headPitchDeg: Double = 0.0,
        headRollDeg: Double = 0.0,
        emotion: String = "calm",
        smileWeight: Double = 0.25,
        browRaise: Double = 0.0,
        blinkOverride: Double = -1.0,
        voiceEnergy: Double = 0.0,
        breathRateHz: Double = 0.23,
        roi: ZoePresenceRoi = ZoePresenceRoi(),
        hazardAlertActive: Bool = false,
        activeSisterKey: String = "zoe",
        horizonLevel: Bool = true,
        stabilityScore: Double = 1.0,
        backdropMode: String = "studio",
        focalLengthMm: Int = 85,
        presenceMode: Bool = false
    ) {
        self.gazeX = gazeX
        self.gazeY = gazeY
        self.headYawDeg = headYawDeg
        self.headPitchDeg = headPitchDeg
        self.headRollDeg = headRollDeg
        self.emotion = emotion
        self.smileWeight = smileWeight
        self.browRaise = browRaise
        self.blinkOverride = blinkOverride
        self.voiceEnergy = voiceEnergy
        self.breathRateHz = breathRateHz
        self.roi = roi
        self.hazardAlertActive = hazardAlertActive
        self.activeSisterKey = activeSisterKey
        self.horizonLevel = horizonLevel
        self.stabilityScore = stabilityScore
        self.backdropMode = backdropMode
        self.focalLengthMm = focalLengthMm
        self.presenceMode = presenceMode
    }

    public static func clamp(_ value: Double, min lo: Double, max hi: Double, fallback: Double) -> Double {
        guard value.isFinite else { return fallback }
        return Swift.max(lo, Swift.min(hi, value))
    }

    public func sanitized() -> ZoePresenceState {
        let cleanEmotion = emotion.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let validEmotion = Self.allowedEmotions.contains(cleanEmotion) ? cleanEmotion : "calm"

        let cleanBackdrop = backdropMode.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let validBackdrop = Self.allowedBackdrops.contains(cleanBackdrop) ? cleanBackdrop : "studio"

        let cleanSister = activeSisterKey.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let validSister = cleanSister.isEmpty ? "zoe" : cleanSister

        let cleanBlink: Double
        if !blinkOverride.isFinite || blinkOverride < 0.0 {
            cleanBlink = -1.0
        } else {
            cleanBlink = Self.clamp(blinkOverride, min: 0.0, max: 1.0, fallback: -1.0)
        }

        return ZoePresenceState(
            gazeX: Self.clamp(gazeX, min: -1.0, max: 1.0, fallback: 0.0),
            gazeY: Self.clamp(gazeY, min: -1.0, max: 1.0, fallback: 0.0),
            headYawDeg: Self.clamp(headYawDeg, min: -22.0, max: 22.0, fallback: 0.0),
            headPitchDeg: Self.clamp(headPitchDeg, min: -16.0, max: 16.0, fallback: 0.0),
            headRollDeg: Self.clamp(headRollDeg, min: -18.0, max: 18.0, fallback: 0.0),
            emotion: validEmotion,
            smileWeight: Self.clamp(smileWeight, min: 0.0, max: 1.0, fallback: 0.25),
            browRaise: Self.clamp(browRaise, min: -0.5, max: 1.0, fallback: 0.0),
            blinkOverride: cleanBlink,
            voiceEnergy: Self.clamp(voiceEnergy, min: 0.0, max: 1.0, fallback: 0.0),
            breathRateHz: Self.clamp(breathRateHz, min: 0.12, max: 0.45, fallback: 0.23),
            roi: roi.sanitized(),
            hazardAlertActive: hazardAlertActive,
            activeSisterKey: validSister,
            horizonLevel: horizonLevel,
            stabilityScore: Self.clamp(stabilityScore, min: 0.0, max: 1.0, fallback: 1.0),
            backdropMode: validBackdrop,
            focalLengthMm: focalLengthMm == 50 ? 50 : 85,
            presenceMode: presenceMode
        )
    }

    public func toJsonString() -> String {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        guard let data = try? encoder.encode(sanitized()),
              let json = String(data: data, encoding: .utf8) else {
            return "{}"
        }
        return json
    }

    public static func fromTelemetry(
        visionSnapshot: ZoeGuidedVisionMathEngine.FrameStepSnapshot?,
        gyroSnapshot: ZoeGyroSnapshot,
        activeSisterKey: String,
        voiceEnergy: Double,
        isSpeaking: Bool,
        isListening: Bool,
        backdropMode: String,
        focalLengthMm: Int,
        presenceMode: Bool
    ) -> ZoePresenceState {
        let roi: ZoePresenceRoi
        let gazeX: Double
        let gazeY: Double
        let hazardActive: Bool

        if let v = visionSnapshot {
            roi = ZoePresenceRoi(
                cx: Double(v.smoothedRoi.cx),
                cy: Double(v.smoothedRoi.cy),
                w: Double(v.smoothedRoi.w),
                h: Double(v.smoothedRoi.h)
            )
            gazeX = clamp(2.0 * (Double(v.smoothedRoi.cx) - 0.5), min: -1.0, max: 1.0, fallback: 0.0)
            gazeY = clamp(2.0 * (0.5 - Double(v.smoothedRoi.cy)), min: -1.0, max: 1.0, fallback: 0.0)
            hazardActive = v.hazardAlertActive
        } else {
            roi = ZoePresenceRoi()
            gazeX = 0.0
            gazeY = 0.0
            hazardActive = false
        }

        let headYawDeg = clamp(gazeX * 14.0, min: -22.0, max: 22.0, fallback: 0.0)
        let headPitchDeg = clamp((-gyroSnapshot.pitchDeg * 0.22) + (gazeY * 6.0), min: -16.0, max: 16.0, fallback: 0.0)
        let headRollDeg = clamp(-gyroSnapshot.rollDeg * 0.35, min: -18.0, max: 18.0, fallback: 0.0)

        let gazeMagnitude = hypot(gazeX, gazeY)
        let emotion: String
        let smileWeight: Double
        let browRaise: Double
        let breathRateHz: Double

        if hazardActive {
            emotion = "caution"
            smileWeight = 0.14
            browRaise = -0.14
            breathRateHz = 0.28
        } else if isSpeaking || voiceEnergy > 0.12 {
            emotion = "warm"
            smileWeight = 0.36
            browRaise = 0.10
            breathRateHz = 0.25
        } else if isListening {
            emotion = "attentive"
            smileWeight = 0.26
            browRaise = 0.12
            breathRateHz = 0.23
        } else if gazeMagnitude > 0.28 {
            emotion = "curious"
            smileWeight = 0.24
            browRaise = 0.22
            breathRateHz = 0.24
        } else {
            emotion = "calm"
            smileWeight = 0.25
            browRaise = 0.0
            breathRateHz = 0.23
        }

        let cleanVoice = isSpeaking ? max(0.32, voiceEnergy) : voiceEnergy
        return ZoePresenceState(
            gazeX: gazeX,
            gazeY: gazeY,
            headYawDeg: headYawDeg,
            headPitchDeg: headPitchDeg,
            headRollDeg: headRollDeg,
            emotion: emotion,
            smileWeight: smileWeight,
            browRaise: browRaise,
            blinkOverride: -1.0,
            voiceEnergy: cleanVoice,
            breathRateHz: breathRateHz,
            roi: roi,
            hazardAlertActive: hazardActive,
            activeSisterKey: activeSisterKey,
            horizonLevel: gyroSnapshot.horizonLevel,
            stabilityScore: gyroSnapshot.stabilityScore,
            backdropMode: backdropMode,
            focalLengthMm: focalLengthMm,
            presenceMode: presenceMode
        ).sanitized()
    }
}

// MARK: - Offline Sandboxed WKURLSchemeHandler (`zoe-body://local/...`)

final class ZoeBodySchemeHandler: NSObject, WKURLSchemeHandler {
    private let rootDirectory: URL

    init(rootDirectory: URL) {
        self.rootDirectory = rootDirectory.standardizedFileURL
        super.init()
    }

    func webView(_ webView: WKWebView, start urlSchemeTask: WKURLSchemeTask) {
        guard let url = urlSchemeTask.request.url else {
            urlSchemeTask.didFailWithError(NSError(domain: "ZoeBody", code: 400))
            return
        }

        var relative = url.path
        while relative.hasPrefix("/") {
            relative.removeFirst()
        }
        if relative.isEmpty {
            relative = "index.html"
        }

        guard let assetURL = resolveBundledAssetURL(relativePath: relative),
              let data = try? Data(contentsOf: assetURL) else {
            let notFound = HTTPURLResponse(
                url: url,
                statusCode: 404,
                httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "text/plain; charset=utf-8"]
            )!
            urlSchemeTask.didReceive(notFound)
            urlSchemeTask.didReceive(Data("Not found".utf8))
            urlSchemeTask.didFinish()
            return
        }

        let mime = Self.mimeType(for: assetURL.pathExtension.lowercased())
        let total = data.count

        if let rangeHeader = urlSchemeTask.request.value(forHTTPHeaderField: "Range"),
           rangeHeader.lowercased().hasPrefix("bytes="),
           total > 0 {
            let spec = rangeHeader.dropFirst("bytes=".count).split(separator: ",").first.map(String.init) ?? ""
            let parts = spec.split(separator: "-", omittingEmptySubsequences: false)
            let start = parts.count > 0 && !parts[0].isEmpty ? (Int(parts[0]) ?? 0) : 0
            let end = parts.count > 1 && !parts[1].isEmpty ? min(total - 1, Int(parts[1]) ?? (total - 1)) : (total - 1)
            if start >= 0 && start < total && end >= start {
                let slice = data.subdata(in: start..<(end + 1))
                let headers: [String: String] = [
                    "Content-Type": mime,
                    "Content-Length": "\(slice.count)",
                    "Content-Range": "bytes \(start)-\(end)/\(total)",
                    "Accept-Ranges": "bytes",
                    "Cache-Control": "no-cache",
                    "Cross-Origin-Resource-Policy": "same-origin"
                ]
                let response = HTTPURLResponse(
                    url: url,
                    statusCode: 206,
                    httpVersion: "HTTP/1.1",
                    headerFields: headers
                )!
                urlSchemeTask.didReceive(response)
                urlSchemeTask.didReceive(slice)
                urlSchemeTask.didFinish()
                return
            }
        }

        let headers: [String: String] = [
            "Content-Type": mime,
            "Content-Length": "\(total)",
            "Accept-Ranges": "bytes",
            "Cache-Control": "no-cache",
            "Cross-Origin-Resource-Policy": "same-origin"
        ]
        let response = HTTPURLResponse(
            url: url,
            statusCode: 200,
            httpVersion: "HTTP/1.1",
            headerFields: headers
        )!
        urlSchemeTask.didReceive(response)
        urlSchemeTask.didReceive(data)
        urlSchemeTask.didFinish()
    }

    func webView(_ webView: WKWebView, stop urlSchemeTask: WKURLSchemeTask) {
        // Synchronous local bundle reads finish immediately; nothing pending to cancel.
    }

    private func resolveBundledAssetURL(relativePath: String) -> URL? {
        let components = relativePath.split(separator: "/").map(String.init)
        if components.contains("..") || components.contains(".") {
            return nil
        }

        let candidate = rootDirectory.appendingPathComponent(relativePath).standardizedFileURL
        let rootPrefix = rootDirectory.path.hasSuffix("/") ? rootDirectory.path : rootDirectory.path + "/"
        guard candidate.path.hasPrefix(rootPrefix) else {
            return nil
        }

        let fileName = candidate.deletingPathExtension().lastPathComponent
        let fileExt = candidate.pathExtension
        let dirParts = components.dropLast()
        let subdirectory = dirParts.isEmpty ? "zoe_body" : "zoe_body/" + dirParts.joined(separator: "/")

        if let direct = Bundle.main.url(
            forResource: fileName,
            withExtension: fileExt.isEmpty ? nil : fileExt,
            subdirectory: subdirectory
        ) {
            return direct
        }
        if FileManager.default.fileExists(atPath: candidate.path) {
            return candidate
        }
        return nil
    }

    static func locateAssetDirectory() -> URL? {
        if let dir = Bundle.main.url(forResource: "zoe_body", withExtension: nil),
           FileManager.default.fileExists(atPath: dir.appendingPathComponent("index.html").path) {
            return dir
        }
        if let res = Bundle.main.resourceURL?.appendingPathComponent("zoe_body"),
           FileManager.default.fileExists(atPath: res.appendingPathComponent("index.html").path) {
            return res
        }
        return nil
    }

    private static func mimeType(for ext: String) -> String {
        switch ext {
        case "html": return "text/html; charset=utf-8"
        case "js": return "application/javascript; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "json", "webmanifest": return "application/json; charset=utf-8"
        case "svg": return "image/svg+xml"
        case "png": return "image/png"
        case "jpg", "jpeg": return "image/jpeg"
        case "webp": return "image/webp"
        case "bin": return "application/octet-stream"
        default: return "application/octet-stream"
        }
    }
}

// MARK: - Sandboxed WebGL2 Host Controller

final class ZoeBodyWebViewController: UIViewController, WKNavigationDelegate {
    private var webView: WKWebView!
    private var isPageLoaded = false
    private var lastAppliedMode = ""
    private var lastAppliedCam = ""
    private var lastAppliedFocal = 0
    private var lastAppliedBackdrop = ""
    private var pendingPresenceJson: String?

    var initialMode: String = "living"
    var initialCam: String = "portrait"
    var initialFocalMm: Int = 85
    var initialBackdrop: String = "studio"
    var transparentBackground: Bool = false
    var allowsInteraction: Bool = true
    var presenceMode: Bool = true
    var cleanEmbed: Bool = true

    override func viewDidLoad() {
        super.viewDidLoad()
        applySurfaceTransparency()

        let configuration = WKWebViewConfiguration()
        configuration.defaultWebpagePreferences.allowsContentJavaScript = true
        configuration.allowsInlineMediaPlayback = true
        configuration.mediaTypesRequiringUserActionForPlayback = []
        configuration.websiteDataStore = .nonPersistent()

        if let rootDir = ZoeBodySchemeHandler.locateAssetDirectory() {
            configuration.setURLSchemeHandler(ZoeBodySchemeHandler(rootDirectory: rootDir), forURLScheme: "zoe-body")
            webView = WKWebView(frame: view.bounds, configuration: configuration)
            configureWebView()
            if let entry = buildBootURL() {
                lastAppliedMode = initialMode
                lastAppliedCam = initialCam
                lastAppliedFocal = initialFocalMm
                lastAppliedBackdrop = initialBackdrop
                webView.load(URLRequest(url: entry))
            }
        } else {
            webView = WKWebView(frame: view.bounds, configuration: configuration)
            configureWebView()
            let bgHex = transparentBackground ? "transparent" : (initialBackdrop == "vellum" ? "#F6EFE2" : "#0C0911")
            let fgHex = initialBackdrop == "vellum" ? "#1D1318" : "#FAF3F5"
            webView.loadHTMLString(
                "<html><body style='background:\(bgHex);color:\(fgHex);font-family:Georgia,serif;padding:24px;'><h3 style='margin:0 0 8px 0;font-weight:500;'>Zoe 3D Presence</h3><p style='font-family:-apple-system,sans-serif;font-size:13px;opacity:0.75;'>Offline v4 atelier bundle (zoe_body) will render here once synced.</p></body></html>",
                baseURL: nil
            )
        }
    }

    private func applySurfaceTransparency() {
        if transparentBackground {
            view.backgroundColor = .clear
            view.isOpaque = false
        } else {
            view.backgroundColor = initialBackdrop == "vellum"
                ? UIColor(red: 246 / 255, green: 239 / 255, blue: 226 / 255, alpha: 1)
                : UIColor(red: 12 / 255, green: 9 / 255, blue: 17 / 255, alpha: 1)
            view.isOpaque = true
        }
    }

    private func configureWebView() {
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.navigationDelegate = self
        webView.isUserInteractionEnabled = !transparentBackground && allowsInteraction
        if transparentBackground {
            webView.isOpaque = false
            webView.backgroundColor = .clear
            webView.scrollView.backgroundColor = .clear
        } else {
            webView.isOpaque = true
            let bg = initialBackdrop == "vellum"
                ? UIColor(red: 246 / 255, green: 239 / 255, blue: 226 / 255, alpha: 1)
                : UIColor(red: 12 / 255, green: 9 / 255, blue: 17 / 255, alpha: 1)
            webView.backgroundColor = bg
            webView.scrollView.backgroundColor = bg
        }
        webView.scrollView.isScrollEnabled = false
        webView.scrollView.bounces = false
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.accessibilityLabel = "Zoe Living 3D Creative Intelligence Presence"
        view.addSubview(webView)
    }

    private func buildBootURL() -> URL? {
        var components = URLComponents()
        components.scheme = "zoe-body"
        components.host = "local"
        components.path = "/index.html"
        var items: [URLQueryItem] = [
            URLQueryItem(name: "mode", value: initialMode),
            URLQueryItem(name: "cam", value: initialCam),
            URLQueryItem(name: "focal", value: "\(initialFocalMm == 50 ? 50 : 85)"),
            URLQueryItem(name: "backdrop", value: transparentBackground ? "transparent" : initialBackdrop),
            URLQueryItem(name: "presence", value: presenceMode ? "1" : "0"),
            URLQueryItem(name: "clean", value: cleanEmbed ? "1" : "0"),
            URLQueryItem(name: "play", value: "1")
        ]
        if transparentBackground {
            items.append(URLQueryItem(name: "transparent", value: "1"))
        }
        components.queryItems = items
        return components.url
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        isPageLoaded = true
        if let pending = pendingPresenceJson {
            pendingPresenceJson = nil
            evaluateBridgePresenceJson(pending)
        }
    }

    func updateStudioOptions(mode: String, cam: String, focalMm: Int, backdrop: String) {
        guard isPageLoaded, let webView else { return }
        if mode != lastAppliedMode {
            lastAppliedMode = mode
            let escaped = escapeJs(mode)
            webView.evaluateJavaScript("window.ZoeBodyBridge && window.ZoeBodyBridge.setMode('\(escaped)');", completionHandler: nil)
        }
        if cam != lastAppliedCam {
            lastAppliedCam = cam
            let escaped = escapeJs(cam)
            webView.evaluateJavaScript("window.ZoeBodyBridge && window.ZoeBodyBridge.setCameraPreset('\(escaped)', false);", completionHandler: nil)
        }
        let normalizedFocal = focalMm == 50 ? 50 : 85
        if normalizedFocal != lastAppliedFocal {
            lastAppliedFocal = normalizedFocal
            webView.evaluateJavaScript("window.ZoeBodyBridge && window.ZoeBodyBridge.setFocalLengthMm(\(normalizedFocal));", completionHandler: nil)
        }
        let targetBackdrop = transparentBackground ? "transparent" : backdrop
        if targetBackdrop != lastAppliedBackdrop {
            lastAppliedBackdrop = targetBackdrop
            let escaped = escapeJs(targetBackdrop)
            webView.evaluateJavaScript("window.ZoeBodyBridge && window.ZoeBodyBridge.setBackdropMode('\(escaped)');", completionHandler: nil)
            applySurfaceTransparency()
            if !transparentBackground {
                let bg = targetBackdrop == "vellum"
                    ? UIColor(red: 246 / 255, green: 239 / 255, blue: 226 / 255, alpha: 1)
                    : UIColor(red: 12 / 255, green: 9 / 255, blue: 17 / 255, alpha: 1)
                webView.backgroundColor = bg
                webView.scrollView.backgroundColor = bg
            }
        }
    }

    func pushPresenceState(_ state: ZoePresenceState) {
        let json = state.toJsonString()
        if !isPageLoaded {
            pendingPresenceJson = json
            return
        }
        evaluateBridgePresenceJson(json)
    }

    private func evaluateBridgePresenceJson(_ json: String) {
        let js = "window.ZoeBodyBridge && window.ZoeBodyBridge.setPresenceState(\(json));"
        webView?.evaluateJavaScript(js, completionHandler: nil)
    }

    private func escapeJs(_ value: String) -> String {
        value
            .replacingOccurrences(of: "\\", with: "\\\\")
            .replacingOccurrences(of: "'", with: "\\'")
            .replacingOccurrences(of: "\n", with: " ")
            .replacingOccurrences(of: "\r", with: " ")
    }

    // Strict offline sandbox: cancel any non-zoe-body URL.
    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let url = navigationAction.request.url else {
            decisionHandler(.cancel)
            return
        }
        if url.scheme?.lowercased() == "zoe-body" {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.cancel)
    }

    deinit {
        webView?.navigationDelegate = nil
        webView?.stopLoading()
    }
}

struct ZoeBodyWebRepresentable: UIViewControllerRepresentable {
    var mode: String
    var cam: String
    var focalMm: Int
    var backdrop: String
    var transparentBackground: Bool
    var allowsInteraction: Bool = true
    var presenceMode: Bool
    var cleanEmbed: Bool
    var presenceState: ZoePresenceState

    func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    func makeUIViewController(context: Context) -> ZoeBodyWebViewController {
        let controller = ZoeBodyWebViewController()
        controller.initialMode = mode
        controller.initialCam = cam
        controller.initialFocalMm = focalMm
        controller.initialBackdrop = backdrop
        controller.transparentBackground = transparentBackground
        controller.allowsInteraction = allowsInteraction
        controller.presenceMode = presenceMode
        controller.cleanEmbed = cleanEmbed
        controller.pushPresenceState(presenceState)
        context.coordinator.lastPresence = presenceState
        return controller
    }

    func updateUIViewController(_ uiViewController: ZoeBodyWebViewController, context: Context) {
        uiViewController.updateStudioOptions(mode: mode, cam: cam, focalMm: focalMm, backdrop: backdrop)
        if context.coordinator.lastPresence != presenceState {
            context.coordinator.lastPresence = presenceState
            uiViewController.pushPresenceState(presenceState)
        }
    }

    final class Coordinator {
        var lastPresence: ZoePresenceState?
    }
}

// MARK: - Reusable Show-Her-The-World Transparent Companion Overlay

struct ZoeShowWorldCompanionOverlay: View {
    let visionSnapshot: ZoeGuidedVisionMathEngine.FrameStepSnapshot?
    let gyroSnapshot: ZoeGyroSnapshot
    let activeSisterKey: String
    let voiceEnergy: Double
    let isSpeaking: Bool
    let isListening: Bool
    var onDismiss: (() -> Void)? = nil

    @State private var dragOffset: CGSize = .zero
    @GestureState private var activeDrag: CGSize = .zero

    private var isSafetyRest: Bool {
        gyroSnapshot.motionState == .tiltedDownRest
    }

    private var currentPresence: ZoePresenceState {
        ZoePresenceState.fromTelemetry(
            visionSnapshot: visionSnapshot,
            gyroSnapshot: gyroSnapshot,
            activeSisterKey: activeSisterKey,
            voiceEnergy: voiceEnergy,
            isSpeaking: isSpeaking,
            isListening: isListening,
            backdropMode: "transparent",
            focalLengthMm: 85,
            presenceMode: true
        )
    }

    var body: some View {
        let sister = ZoeSisters.resolve(activeSisterKey)
        let sisterAccent = Color(hex: sister.accentHex)

        ZStack(alignment: .topTrailing) {
            ZoeBodyWebRepresentable(
                mode: "living",
                cam: "portrait",
                focalMm: 85,
                backdrop: "transparent",
                transparentBackground: true,
                allowsInteraction: false,
                presenceMode: true,
                cleanEmbed: true,
                presenceState: currentPresence
            )
            .allowsHitTesting(false)
            .frame(width: 132, height: 184)
            .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 20, style: .continuous)
                    .stroke(
                        LinearGradient(
                            colors: [GemPalette.ochre.opacity(0.65), sisterAccent.opacity(0.45)],
                            startPoint: .topLeading,
                            endPoint: .bottomTrailing
                        ),
                        lineWidth: 0.9
                    )
            )
            .overlay(alignment: .bottomLeading) {
                HStack(spacing: 4) {
                    Circle()
                        .fill(sisterAccent)
                        .frame(width: 5.5, height: 5.5)
                    Text(sister.name)
                        .font(.system(size: 10, weight: .semibold, design: .serif))
                        .foregroundStyle(Color(hex: "#FAF3F5"))
                }
                .padding(.horizontal, 7)
                .padding(.vertical, 3)
                .background(Capsule().fill(Color(hex: "#0C0911").opacity(0.62)))
                .padding(6)
            }

            if let onDismiss {
                Button(action: onDismiss) {
                    Image(systemName: "xmark")
                        .font(.system(size: 10, weight: .semibold))
                        .foregroundStyle(Color(hex: "#FAF3F5"))
                        .frame(width: 24, height: 24)
                        .background(Circle().fill(Color(hex: "#0C0911").opacity(0.68)))
                        .overlay(Circle().stroke(GemPalette.ochre.opacity(0.45), lineWidth: 0.7))
                }
                .buttonStyle(.plain)
                .padding(6)
                .accessibilityLabel("Hide Zoe Show-Her-The-World companion")
            }
        }
        .contentShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
        .opacity(isSafetyRest ? 0.16 : 1.0)
        .scaleEffect(isSafetyRest ? 0.94 : 1.0)
        .animation(.easeInOut(duration: 0.25), value: isSafetyRest)
        .offset(x: dragOffset.width + activeDrag.width, y: dragOffset.height + activeDrag.height)
        .gesture(
            DragGesture()
                .updating($activeDrag) { value, state, _ in
                    state = value.translation
                }
                .onEnded { value in
                    dragOffset.width = max(-180, min(40, dragOffset.width + value.translation.width))
                    dragOffset.height = max(-40, min(260, dragOffset.height + value.translation.height))
                }
        )
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Zoe 3D Living Presence Show-Her-The-World companion")
    }
}

// MARK: - Full-Screen Atelier Studio View (`ZoeBodyPresenceView`)

struct ZoeBodyPresenceView: View {
    var onOpenTalk: (() -> Void)? = nil

    @StateObject private var speaker = Speaker()
    @StateObject private var gyroEngine = ZoeGyroscopeEngine()

    @State private var selectedMode = "living"
    @State private var focalLengthMm = 85
    @State private var backdropMode = "studio"
    @State private var voiceEnergy = 0.0
    @State private var isSpeaking = false
    @State private var statusBanner = "Creative Intelligence · Haute-Couture Atelier"

    private let modes: [(key: String, label: String)] = [
        ("living", "Living"),
        ("marble", "Marble"),
        ("split", "Da Vinci Split"),
        ("ecorche", "Ecorche"),
        ("skeleton", "Osteology"),
        ("bronze", "Bronze")
    ]

    private var camPreset: String {
        focalLengthMm == 50 ? "full" : "portrait"
    }

    private var isVellum: Bool {
        backdropMode == "vellum"
    }

    private var presenceState: ZoePresenceState {
        ZoePresenceState.fromTelemetry(
            visionSnapshot: nil,
            gyroSnapshot: gyroEngine.snapshot,
            activeSisterKey: "zoe",
            voiceEnergy: voiceEnergy,
            isSpeaking: isSpeaking,
            isListening: false,
            backdropMode: backdropMode,
            focalLengthMm: focalLengthMm,
            presenceMode: true
        )
    }

    var body: some View {
        let fgInk = isVellum ? Color(hex: "#1D1318") : Color(hex: "#FAF3F5")
        let mutedInk = isVellum ? Color(hex: "#6B5760") : Color(hex: "#B8A4AC")
        let cardFill = isVellum ? Color(hex: "#EFE6D8").opacity(0.92) : Color(hex: "#140D1B").opacity(0.86)
        let deskBg = isVellum ? Color(hex: "#F6EFE2") : Color(hex: "#0C0911")

        ZStack {
            deskBg.ignoresSafeArea()

            ZoeBodyWebRepresentable(
                mode: selectedMode,
                cam: camPreset,
                focalMm: focalLengthMm,
                backdrop: backdropMode,
                transparentBackground: false,
                presenceMode: true,
                cleanEmbed: true,
                presenceState: presenceState
            )
            .ignoresSafeArea(edges: .bottom)

            VStack(spacing: 0) {
                // Editorial Top Framing Bar
                HStack(spacing: 10) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Zoe · Living Presence")
                            .font(.system(size: 16, weight: .semibold, design: .serif))
                            .foregroundStyle(fgInk)
                        Text(statusBanner)
                            .font(.system(size: 11, weight: .medium, design: .monospaced))
                            .foregroundStyle(GemPalette.ochre)
                            .lineLimit(1)
                    }
                    Spacer()

                    Button {
                        focalLengthMm = (focalLengthMm == 85) ? 50 : 85
                    } label: {
                        Text(focalLengthMm == 85 ? "85 mm Face" : "50 mm Figure")
                            .font(.system(size: 11.5, weight: .semibold, design: .monospaced))
                            .foregroundStyle(fgInk)
                            .padding(.horizontal, 11)
                            .frame(minHeight: 34)
                            .background(Capsule().fill(cardFill))
                            .overlay(Capsule().stroke(GemPalette.ochre.opacity(0.45), lineWidth: 0.8))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Switch portrait focal length between 85 mm face and 50 mm full figure")

                    Button {
                        backdropMode = (backdropMode == "studio") ? "vellum" : "studio"
                    } label: {
                        Text(isVellum ? "Vellum" : "Obsidian")
                            .font(.system(size: 11.5, weight: .semibold))
                            .foregroundStyle(fgInk)
                            .padding(.horizontal, 11)
                            .frame(minHeight: 34)
                            .background(Capsule().fill(cardFill))
                            .overlay(Capsule().stroke(GemPalette.ochre.opacity(0.45), lineWidth: 0.8))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Toggle studio backdrop between Obsidian Velvet and Archival Vellum")
                }
                .padding(.horizontal, 14)
                .padding(.top, 8)

                Spacer()

                // Restrained Editorial Bottom Dock
                VStack(spacing: 10) {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(modes, id: \.key) { item in
                                let active = selectedMode == item.key
                                Button {
                                    selectedMode = item.key
                                } label: {
                                    Text(item.label)
                                        .font(.system(size: 12.5, weight: active ? .semibold : .medium, design: .serif))
                                        .foregroundStyle(active ? (isVellum ? Color(hex: "#FAF3F5") : Color(hex: "#0C0911")) : fgInk)
                                        .padding(.horizontal, 13)
                                        .frame(minHeight: 34)
                                        .background(
                                            Capsule().fill(active ? GemPalette.ochre : cardFill)
                                        )
                                        .overlay(
                                            Capsule().stroke(GemPalette.ochre.opacity(active ? 0.9 : 0.35), lineWidth: 0.8)
                                        )
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        .padding(.horizontal, 14)
                    }

                    HStack(spacing: 10) {
                        Button {
                            triggerAtelierVoiceGreeting()
                        } label: {
                            HStack(spacing: 6) {
                                Image(systemName: isSpeaking ? "waveform" : "speaker.wave.2")
                                    .font(.system(size: 13, weight: .semibold))
                                Text(isSpeaking ? "Speaking…" : "Speak")
                                    .font(.system(size: 13.5, weight: .semibold))
                            }
                            .foregroundStyle(Color(hex: "#FAF3F5"))
                            .frame(maxWidth: .infinity, minHeight: 42)
                            .background(Capsule().fill(GemPalette.ruby))
                        }
                        .buttonStyle(.plain)

                        if let onOpenTalk {
                            Button(action: onOpenTalk) {
                                HStack(spacing: 6) {
                                    Image(systemName: "bubble.left.and.bubble.right")
                                        .font(.system(size: 13, weight: .medium))
                                    Text("Talk")
                                        .font(.system(size: 13.5, weight: .medium))
                                }
                                .foregroundStyle(fgInk)
                                .frame(maxWidth: .infinity, minHeight: 42)
                                .background(Capsule().fill(cardFill))
                                .overlay(Capsule().stroke(GemPalette.ochre.opacity(0.45), lineWidth: 0.8))
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .padding(.horizontal, 14)

                    Text("NuClide Research · Creative Intelligence · Advisory computational presence · Non-clinical")
                        .font(.system(size: 10, weight: .medium, design: .monospaced))
                        .foregroundStyle(mutedInk)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 16)
                        .padding(.bottom, 8)
                }
                .padding(.top, 10)
                .background(
                    LinearGradient(
                        colors: [deskBg.opacity(0.0), deskBg.opacity(0.84)],
                        startPoint: .top,
                        endPoint: .bottom
                    )
                    .ignoresSafeArea(edges: .bottom)
                )
            }
        }
        .onAppear {
            gyroEngine.start()
            speaker.onFinish = {
                isSpeaking = false
                voiceEnergy = 0.0
                statusBanner = "Creative Intelligence · Haute-Couture Atelier"
            }
        }
        .onDisappear {
            gyroEngine.stop()
            speaker.stop()
            isSpeaking = false
            voiceEnergy = 0.0
        }
    }

    private func triggerAtelierVoiceGreeting() {
        if isSpeaking {
            speaker.stop()
            isSpeaking = false
            voiceEnergy = 0.0
            statusBanner = "Creative Intelligence · Haute-Couture Atelier"
            return
        }
        isSpeaking = true
        voiceEnergy = 0.65
        statusBanner = "Zoe · Creative Intelligence Speaking"
        speaker.speak(
            "Hello, I am Zoe, your Creative Intelligence companion. You can explore the 85 millimeter portrait or 50 millimeter full figure right here offline.",
            profile: .zoe
        )
    }
}

import SwiftUI
import UIKit

// MARK: - Theme selection (System Light/Dark + 1-tap toggle)

enum ZoeticTheme: Int, CaseIterable {
    case system = 0
    case light = 1
    case dark = 2

    static let storageKey = "zoe.themeMode"

    var colorScheme: ColorScheme? {
        switch self {
        case .system: return nil
        case .light: return .light
        case .dark: return .dark
        }
    }

    var label: String {
        switch self {
        case .system: return "System"
        case .light: return "Light"
        case .dark: return "Dark"
        }
    }

    func toggled(from active: ColorScheme) -> ZoeticTheme {
        active == .dark ? .light : .dark
    }
}

// MARK: - Symmetrical Illuminated Fine-Press Folio Palette (Archival Vellum & Nocturnal Velvet)

private func zoeColor(light: UInt32, dark: UInt32) -> Color {
    Color(UIColor { trait in
        let value = trait.userInterfaceStyle == .dark ? dark : light
        return UIColor(
            red: CGFloat((value >> 16) & 0xFF) / 255,
            green: CGFloat((value >> 8) & 0xFF) / 255,
            blue: CGFloat(value & 0xFF) / 255,
            alpha: 1)
    })
}

extension UIColor {
    convenience init(hex: String, alpha: CGFloat = 1.0) {
        let cleaned = hex.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "#", with: "")
        var rgb: UInt64 = 0xA61C3C
        if cleaned.count == 6 {
            Scanner(string: cleaned).scanHexInt64(&rgb)
        }
        self.init(
            red: CGFloat((rgb >> 16) & 0xFF) / 255.0,
            green: CGFloat((rgb >> 8) & 0xFF) / 255.0,
            blue: CGFloat(rgb & 0xFF) / 255.0,
            alpha: alpha
        )
    }
}

extension Color {
    init(hex: String, opacity: Double = 1.0) {
        let cleaned = hex.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "#", with: "")
        var rgb: UInt64 = 0xA61C3C
        if cleaned.count == 6 {
            Scanner(string: cleaned).scanHexInt64(&rgb)
        }
        self.init(
            red: Double((rgb >> 16) & 0xFF) / 255.0,
            green: Double((rgb >> 8) & 0xFF) / 255.0,
            blue: Double(rgb & 0xFF) / 255.0,
            opacity: opacity
        )
    }
}

enum GemPalette {
    static let paperDesk = zoeColor(light: 0xF6EFE2, dark: 0x11070E)
    static let surface = zoeColor(light: 0xFBF7EF, dark: 0x1C0E18)
    static let surfaceHigh = zoeColor(light: 0xEFE5D3, dark: 0x24121E)
    static let hairline = zoeColor(light: 0xD9C8AA, dark: 0x3A2131)
    static let ink = zoeColor(light: 0x1D1318, dark: 0xFAF3F5)
    static let muted = zoeColor(light: 0x76626B, dark: 0xA48F98)

    static let cobalt = zoeColor(light: 0x15616D, dark: 0x2BC4CC)     // Peacock Teal (Folio accent)
    static let ruby = zoeColor(light: 0xA61C3C, dark: 0xF43F5E)       // Living Ruby
    static let seafoam = zoeColor(light: 0x15616D, dark: 0x2BC4CC)    // Peacock Teal
    static let ochre = zoeColor(light: 0xB88A2E, dark: 0xE8C059)      // Burnished Gold
    static let mulberry = zoeColor(light: 0x7A2E58, dark: 0xD7AEFB)   // Velvet Plum
    static let emerald = zoeColor(light: 0x1F5C45, dark: 0x6EE7A8)    // Botanical Emerald

    static let primaryButtonFill = zoeColor(light: 0xA61C3C, dark: 0xF43F5E)
    static let primaryButtonInk = zoeColor(light: 0xFAF3F5, dark: 0x11070E)
    static let liveButtonFill = zoeColor(light: 0xA61C3C, dark: 0x331223)
    static let liveButtonInk = zoeColor(light: 0xFAF3F5, dark: 0xFDE2E7)

    /// Optical glass of the camera viewport stays dark in every theme.
    static let opticalGlass = Color(red: 17 / 255, green: 7 / 255, blue: 14 / 255)

    static let greetingGradient = LinearGradient(
        colors: [ruby, ochre, seafoam],
        startPoint: .leading,
        endPoint: .trailing
    )
}

// MARK: - Zapps

enum ZappID: String, CaseIterable, Identifiable {
    case body, brain, vision, talk, live, creative, arcade, vault, maps, volume, trinity, device, safeconvert

    var id: String { rawValue }

    var title: String {
        switch self {
        case .body: return "Zoe 3D Presence"
        case .brain: return "Dorothy 3d brain"
        case .vision: return "Guided vision"
        case .talk: return "Talk"
        case .live: return "Zoe Explore"
        case .creative: return "Creative Studio"
        case .arcade: return "Zoe Arcade"
        case .vault: return "Privacy Vault"
        case .maps: return "Maps & Safety"
        case .volume: return "Accessible volume"
        case .trinity: return "Trinity"
        case .device: return "Device field"
        case .safeconvert: return "SafeConvert"
        }
    }

    var simpleHelper: String {
        switch self {
        case .body: return "Living atelier portrait & full figure"
        case .brain: return "interactive 3d brain, live mri & atlas"
        case .vision: return "Look around & read aloud"
        case .talk: return "Chat, voice & 9 Sisters"
        case .live: return "Voice orb & live camera"
        case .creative: return "Photos, art & stories"
        case .arcade: return "Offline mini-games"
        case .vault: return "Encrypted notes & keys"
        case .maps: return "GPS, maps & safety"
        case .volume: return "Count open choices clearly"
        case .trinity: return "Link phone & computer"
        case .device: return "Battery & speaker check"
        case .safeconvert: return "Units & private safety"
        }
    }

    var systemImage: String {
        switch self {
        case .body: return "figure.stand"
        case .brain: return "brain.head.profile"
        case .vision: return "eye"
        case .talk: return "bubble.left.and.bubble.right"
        case .live: return "waveform.circle"
        case .creative: return "photo.artframe"
        case .arcade: return "gamecontroller"
        case .vault: return "lock.shield"
        case .maps: return "map"
        case .volume: return "chart.bar"
        case .trinity: return "triangle"
        case .device: return "battery.100"
        case .safeconvert: return "arrow.left.arrow.right"
        }
    }

    var accent: Color {
        switch self {
        case .body, .talk, .safeconvert: return GemPalette.ruby
        case .brain, .creative: return GemPalette.ochre
        case .vision, .live, .trinity: return GemPalette.cobalt
        case .arcade, .volume, .device: return GemPalette.emerald
        case .vault, .maps: return GemPalette.seafoam
        }
    }
}

/// User-ordered Zapps, persisted locally in UserDefaults (never leaves the device).
final class ZappOrderStore: ObservableObject {
    private static let key = "zoe.zappOrder"
    @Published private(set) var order: [ZappID]

    init() {
        let saved = UserDefaults.standard.stringArray(forKey: ZappOrderStore.key) ?? []
        var resolved = saved.compactMap { ZappID(rawValue: $0) }
        for id in ZappID.allCases where !resolved.contains(id) {
            resolved.append(id)
        }
        order = resolved
    }

    func moveToTop(_ id: ZappID) {
        guard let index = order.firstIndex(of: id), index > 0 else { return }
        var next = order
        next.remove(at: index)
        next.insert(id, at: 0)
        commit(next)
    }

    func moveUp(_ id: ZappID) {
        guard let index = order.firstIndex(of: id), index > 0 else { return }
        var next = order
        next.swapAt(index, index - 1)
        commit(next)
    }

    func moveDown(_ id: ZappID) {
        guard let index = order.firstIndex(of: id), index < order.count - 1 else { return }
        var next = order
        next.swapAt(index, index + 1)
        commit(next)
    }

    func reset() {
        commit(ZappID.allCases)
    }

    private func commit(_ next: [ZappID]) {
        order = next
        UserDefaults.standard.set(next.map { $0.rawValue }, forKey: ZappOrderStore.key)
    }
}

// MARK: - Symmetrical Illuminated Fine-Press Folio Backdrop & Crest

/// Gilded Living Ruby + Burnished Gold circular portrait crest for Zoe's official painting.
struct ZoePortraitCrest: View {
    var size: CGFloat = 46

    var body: some View {
        let outerSize = size
        let innerSize = max(16, size - 4)
        ZStack {
            Circle()
                .fill(GemPalette.surface)
                .frame(width: outerSize, height: outerSize)
            Image("ZoeOfficialPortrait")
                .resizable()
                .scaledToFill()
                .frame(width: innerSize, height: innerSize)
                .clipShape(Circle())
            Circle()
                .strokeBorder(GemPalette.ruby, lineWidth: max(1.4, size * 0.045))
                .frame(width: innerSize, height: innerSize)
            Circle()
                .strokeBorder(GemPalette.ochre.opacity(0.9), lineWidth: max(1.0, size * 0.032))
                .frame(width: outerSize, height: outerSize)
        }
        .frame(width: outerSize, height: outerSize)
    }
}

/// Candlelit Archival Vellum / Nocturnal Velvet ambient backdrop.
struct GeminiAmbientBackdrop: View {
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        ZStack {
            GemPalette.paperDesk
            RadialGradient(
                colors: colorScheme == .dark
                    ? [
                        Color(red: 166 / 255, green: 28 / 255, blue: 60 / 255).opacity(0.28),
                        Color(red: 184 / 255, green: 138 / 255, blue: 46 / 255).opacity(0.14),
                        Color.clear
                    ]
                    : [
                        Color(red: 184 / 255, green: 138 / 255, blue: 46 / 255).opacity(0.16),
                        Color(red: 166 / 255, green: 28 / 255, blue: 60 / 255).opacity(0.08),
                        Color.clear
                    ],
                center: UnitPoint(x: 0.5, y: 0.14),
                startRadius: 12,
                endRadius: 460
            )
            RadialGradient(
                colors: colorScheme == .dark
                    ? [
                        Color(red: 21 / 255, green: 97 / 255, blue: 109 / 255).opacity(0.22),
                        Color.clear
                    ]
                    : [
                        Color(red: 21 / 255, green: 97 / 255, blue: 109 / 255).opacity(0.08),
                        Color.clear
                    ],
                center: UnitPoint(x: 0.5, y: 0.88),
                startRadius: 10,
                endRadius: 400
            )
        }
        .ignoresSafeArea()
        .accessibilityHidden(true)
    }
}

struct GemCardStyle: ViewModifier {
    var radius: CGFloat = 22

    func body(content: Content) -> some View {
        content
            .background(
                RoundedRectangle(cornerRadius: radius, style: .continuous)
                    .fill(GemPalette.surface)
            )
            .overlay(
                RoundedRectangle(cornerRadius: radius, style: .continuous)
                    .stroke(GemPalette.ochre.opacity(0.28), lineWidth: 0.9)
            )
    }
}

extension View {
    func gemCard(radius: CGFloat = 22) -> some View {
        modifier(GemCardStyle(radius: radius))
    }

    func gemScreen() -> some View {
        background(GeminiAmbientBackdrop())
    }
}

struct GemKeycapButtonStyle: ButtonStyle {
    var accent: Color = GemPalette.cobalt

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.medium))
            .foregroundStyle(GemPalette.ink)
            .frame(maxWidth: .infinity, minHeight: 50)
            .padding(.horizontal, 16)
            .background(
                Capsule(style: .continuous)
                    .fill(configuration.isPressed ? GemPalette.surfaceHigh : GemPalette.surface)
            )
            .opacity(configuration.isPressed ? 0.88 : 1)
    }
}

struct GemPrimaryButtonStyle: ButtonStyle {
    var accent: Color = GemPalette.primaryButtonFill
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.medium))
            .foregroundStyle(GemPalette.primaryButtonInk)
            .frame(maxWidth: .infinity, minHeight: 54)
            .padding(.horizontal, 18)
            .background(
                Capsule(style: .continuous)
                    .fill(accent.opacity(configuration.isPressed ? 0.82 : 1))
            )
            .opacity(isEnabled ? 1 : 0.42)
    }
}

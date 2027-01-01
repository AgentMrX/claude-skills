// Apple's Object Capture on the frames of one clip: photo LIST OUT [detail]
// LIST has lines "name<TAB>picture<TAB>matte" in the order of time. Writes OUT/model.usdz and OUT/poses.json.
// Exit codes: 0 done, 2 not supported on this computer, 3 it gave up, 1 anything else.
import CoreImage
import Foundation
import RealityKit

setvbuf(stdout, nil, _IOLBF, 0)
let arguments = CommandLine.arguments
guard PhotogrammetrySession.isSupported else {
    print("Object Capture is not supported on this computer")
    exit(2)
}
let rows = try String(contentsOfFile: arguments[1], encoding: .utf8).split(separator: "\n").map { $0.components(separatedBy: "\t") }
let out = URL(fileURLWithPath: arguments[2])
let details: [String: PhotogrammetrySession.Request.Detail] = ["preview": .preview, "reduced": .reduced, "medium": .medium, "full": .full]
let detail = details[arguments.count > 3 ? arguments[3] : "medium"] ?? .medium
let context = CIContext()

// Object Capture takes only buffers that are backed by an IOSurface.
func buffer(_ file: String, _ format: OSType) -> CVPixelBuffer {
    guard let picture = CIImage(contentsOf: URL(fileURLWithPath: file)) else {
        print("cannot read \(file)")
        exit(1)
    }
    var result: CVPixelBuffer?
    let surface = [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary
    CVPixelBufferCreate(nil, Int(picture.extent.width), Int(picture.extent.height), format, surface, &result)
    let gray = format == kCVPixelFormatType_OneComponent8
    context.render(picture, to: result!, bounds: picture.extent, colorSpace: gray ? nil : CGColorSpace(name: CGColorSpace.sRGB))
    return result!
}

let samples = rows.enumerated().lazy.map { (k, row) -> PhotogrammetrySample in
    var sample = PhotogrammetrySample(id: k, image: buffer(row[1], kCVPixelFormatType_32BGRA))
    sample.objectMask = buffer(row[2], kCVPixelFormatType_OneComponent8)
    return sample
}
var configuration = PhotogrammetrySession.Configuration()
configuration.sampleOrdering = .sequential
configuration.featureSensitivity = .high
configuration.isObjectMaskingEnabled = true
let session = try PhotogrammetrySession(input: samples, configuration: configuration)
let start = Date()
var failed = false

func writePoses(_ poses: PhotogrammetrySession.Poses) throws {
    var lines = [[String: Any]]()
    for (k, p) in poses.posesBySample {
        let t = p.translation, q = p.rotation.vector
        lines.append(["name": rows[k][0], "t": [t.x, t.y, t.z], "q": [q.x, q.y, q.z, q.w]])
    }
    print("placed \(lines.count) of \(rows.count) frames after \(Int(Date().timeIntervalSince(start))) s")
    try JSONSerialization.data(withJSONObject: lines).write(to: out.appendingPathComponent("poses.json"))
}

Task {
    do {
        for try await message in session.outputs {
            switch message {
            case .requestComplete(_, .poses(let poses)):
                try writePoses(poses)
            case .requestError(let request, let error):
                print("failed: \(request) \(error)")
                failed = true
            case .invalidSample(let k, let reason):
                print("frame \(rows[k][0]) is not usable: \(reason)")
            case .processingComplete:
                print("complete after \(Int(Date().timeIntervalSince(start))) s")
                exit(failed ? 3 : 0)
            case .processingCancelled:
                exit(3)
            default:
                break
            }
        }
    } catch {
        print("failed: \(error)")
        exit(3)
    }
}
try session.process(requests: [.poses, .modelFile(url: out.appendingPathComponent("model.usdz"), detail: detail)])
RunLoop.main.run()

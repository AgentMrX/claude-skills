// Soft matte of the person with Apple's Vision. Reads lines "picture<TAB>matte.png" from standard input.
import CoreImage
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

let context = CIContext()

func fail(_ text: String) -> Never {
    FileHandle.standardError.write((text + "\n").data(using: .utf8)!)
    exit(1)
}

func matte(_ source: String, _ target: String) throws {
    guard let picture = CIImage(contentsOf: URL(fileURLWithPath: source)) else { fail("cannot read \(source)") }
    let request = VNGeneratePersonSegmentationRequest()
    request.qualityLevel = .accurate
    request.outputPixelFormat = kCVPixelFormatType_OneComponent8
    try VNImageRequestHandler(ciImage: picture, options: [:]).perform([request])
    guard let result = request.results?.first else { fail("no matte for \(source)") }
    let small = CIImage(cvPixelBuffer: result.pixelBuffer)
    let size = picture.extent
    let large = small.samplingLinear().transformed(by: CGAffineTransform(scaleX: size.width / small.extent.width,
                                                                       y: size.height / small.extent.height))
    let gray = CGColorSpaceCreateDeviceGray()
    guard let image = context.createCGImage(large, from: size, format: .L8, colorSpace: gray),
          let file = CGImageDestinationCreateWithURL(URL(fileURLWithPath: target) as CFURL, UTType.png.identifier as CFString, 1, nil)
    else { fail("cannot write \(target)") }
    CGImageDestinationAddImage(file, image, nil)
    if !CGImageDestinationFinalize(file) { fail("cannot write \(target)") }
}

while let line = readLine() {
    let parts = line.components(separatedBy: "\t")
    if parts.count == 2 {
        try autoreleasepool { try matte(parts[0], parts[1]) }
    }
}

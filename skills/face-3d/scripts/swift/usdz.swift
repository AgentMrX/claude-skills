// Points and triangles of a .usdz model as raw numbers: usdz MODEL.usdz FOLDER writes v.bin (float32 x y z) and f.bin (uint32 a b c).
import Foundation
import ModelIO

let arguments = CommandLine.arguments
let asset = MDLAsset(url: URL(fileURLWithPath: arguments[1]))
let folder = URL(fileURLWithPath: arguments[2])
var points = [Float]()
var corners = [UInt32]()

for mesh in asset.childObjects(of: MDLMesh.self).compactMap({ $0 as? MDLMesh }) {
    let place = MDLTransform.globalTransform(with: mesh, atTime: 0)
    guard let data = mesh.vertexAttributeData(forAttributeNamed: MDLVertexAttributePosition, as: .float3) else { continue }
    let base = UInt32(points.count / 3)
    for i in 0..<mesh.vertexCount {
        let p = data.dataStart.advanced(by: i * data.stride).assumingMemoryBound(to: Float.self)
        let q = place * SIMD4<Float>(p[0], p[1], p[2], 1)
        points += [q.x, q.y, q.z]
    }
    for part in (mesh.submeshes ?? []).compactMap({ $0 as? MDLSubmesh }) where part.geometryType == .triangles {
        let map = part.indexBuffer(asIndexType: .uInt32).map()
        let index = map.bytes.assumingMemoryBound(to: UInt32.self)
        for i in 0..<part.indexCount { corners.append(index[i] + base) }
    }
}

if corners.isEmpty {
    print("no triangles in \(arguments[1])")
    exit(1)
}
try points.withUnsafeBytes { try Data($0).write(to: folder.appendingPathComponent("v.bin")) }
try corners.withUnsafeBytes { try Data($0).write(to: folder.appendingPathComponent("f.bin")) }
print(points.count / 3, "points,", corners.count / 3, "triangles")

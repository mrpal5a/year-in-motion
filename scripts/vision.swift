// Mac only, runs on this computer. scan: faces, text, codes and the main subject of each picture. cut: the people or main object without background.
import Foundation
import Vision
import CoreImage
let a = CommandLine.arguments, ctx = CIContext(), lock = NSLock()
func say(_ d: [String: Any]) { let j = try! JSONSerialization.data(withJSONObject: d); lock.lock(); print(String(data: j, encoding: .utf8)!); lock.unlock() }
func r3(_ v: CGFloat) -> Double { (Double(v) * 1000).rounded() / 1000 }
let files = Array(a.dropFirst(a[1] == "cut" ? 3 : 2))
DispatchQueue.concurrentPerform(iterations: files.count) { i in autoreleasepool {
  let u = URL(fileURLWithPath: files[i]), id = u.deletingPathExtension().lastPathComponent, h = VNImageRequestHandler(url: u)
  do {
    if a[1] == "scan" {
      let f = VNDetectFaceRectanglesRequest(), t = VNRecognizeTextRequest(), b = VNDetectBarcodesRequest(), s = VNGenerateAttentionBasedSaliencyImageRequest()
      t.recognitionLevel = .fast
      try h.perform([f, t, b, s])
      let faces = (f.results ?? []).map { [r3($0.boundingBox.minX), r3(1 - $0.boundingBox.maxY), r3($0.boundingBox.width), r3($0.boundingBox.height)] }
      let o = s.results?.first?.salientObjects?.first?.boundingBox
      say(["id": id, "faces": faces, "text": (t.results ?? []).reduce(0) { $0 + ($1.topCandidates(1).first?.string.count ?? 0) }, "codes": b.results?.count ?? 0, "subject": o.map { [r3($0.midX), r3(1 - $0.midY)] } ?? []])
    } else if #available(macOS 14.0, *) {
      let r = VNGenerateForegroundInstanceMaskRequest(); try h.perform([r])
      guard let o = r.results?.first else { say(["id": id, "found": 0]); return }
      let px = try o.generateMaskedImage(ofInstances: o.allInstances, from: h, croppedToInstancesExtent: false)
      try ctx.writePNGRepresentation(of: CIImage(cvPixelBuffer: px), to: URL(fileURLWithPath: a[2] + "/" + id + ".png"), format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
      say(["id": id, "found": o.allInstances.count])
    } else { say(["id": id, "found": 0]) }
  } catch { say(["id": id, "error": error.localizedDescription]) }
} }

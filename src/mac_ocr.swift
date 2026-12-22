// Local OCR for single upright PNGs on stdin. Requires the macOS Swift toolchain.
import Foundation
import Vision
import ImageIO

struct Word: Encodable {
    let text: String
    let box: [Double]
}
struct Line: Encodable { let words: [Word] }
struct Trace: Encodable {
    let width: Int
    let height: Int
    let lines: [Line]
}
enum CaptureError: Error { case invalidImage }
let data = FileHandle.standardInput.readDataToEndOfFile()
guard let source = CGImageSourceCreateWithData(data as CFData, nil),
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
    throw CaptureError.invalidImage
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])
let width = Double(image.width)
let height = Double(image.height)
var lines: [Line] = []
for observation in request.results ?? [] {
    guard let candidate = observation.topCandidates(1).first else { continue }
    var words: [Word] = []
    for token in candidate.string.split(whereSeparator: { $0.isWhitespace }) {
        let bounds = try candidate.boundingBox(for: token.startIndex..<token.endIndex)
        let box = bounds?.boundingBox ?? observation.boundingBox
        // Vision normalizes from bottom left. The redactor expects pixels from top left.
        words.append(Word(text: String(token), box: [
            Double(box.minX)*width, (1-Double(box.maxY))*height,
            Double(box.maxX)*width, (1-Double(box.minY))*height
        ]))
    }
    if !words.isEmpty { lines.append(Line(words: words)) }
}
let trace = Trace(width: image.width, height: image.height, lines: lines)
FileHandle.standardOutput.write(try JSONEncoder().encode(trace))

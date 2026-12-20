// swift scripts/cut-stream-avplayer.swift <master playlist URL> <seconds> <frame>…
// The phone's cut stream (src/server/edit/stream.ts) played by AVFoundation, the engine Safari uses for HLS on the
// iPhone and the Mac, without opening a window: the item gets ready, its length, its tracks; it plays through to the
// end at 4x with no error or stall logged; then, for each frame number given, a seek with no tolerance and the
// picture there (mean of R, G, B over a 16x16 grid), so the caller can compare it with ffmpeg's frames.
import AVFoundation
import CoreVideo
import Foundation

let args = CommandLine.arguments
guard args.count >= 3, let url = URL(string: args[1]), let length = Double(args[2]) else { print("usage: <url> <seconds> <frame>…"); exit(2) }
let fps = 24.0
let frames = args.dropFirst(3).compactMap { Int($0) }

let item = AVPlayerItem(url: url)
let out = AVPlayerItemVideoOutput(pixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
item.add(out)
let player = AVPlayer(playerItem: item)
player.isMuted = true
player.automaticallyWaitsToMinimizeStalling = false

func wait(_ s: Double, until: () -> Bool) -> Bool {
  let end = Date().addingTimeInterval(s)
  while Date() < end {
    if until() { return true }
    RunLoop.current.run(until: Date().addingTimeInterval(0.02))
  }
  return until()
}
func say(_ ok: Bool, _ what: String) { print("\(ok ? "ok" : "FAIL") · \(what)") }

let ready = wait(20) { item.status != .unknown }
say(ready && item.status == .readyToPlay, "AVPlayer reads the stream: status \(item.status.rawValue) \(item.error?.localizedDescription ?? "")")
if item.status != .readyToPlay { exit(1) }
let dur = item.duration.seconds
say(abs(dur - length) < 0.001, "its length is the cut's: \(dur) s (the cut \(length) s)")
let kinds = item.tracks.compactMap { $0.assetTrack?.mediaType.rawValue }
say(kinds.contains("vide") && kinds.contains("soun"), "picture and sound: \(kinds)")

player.play()
let t0 = Date()
var gaps = 0.0, last = 0.0, lastAt = Date()
let ended = wait(length + 20) {
  let now = item.currentTime().seconds
  if now != last { let wall = Date().timeIntervalSince(lastAt); if wall > 0.25 { gaps = max(gaps, wall) }; last = now; lastAt = Date() }
  return now >= length - 0.05
}
let reached = item.currentTime().seconds
say(ended && reached >= length - 0.1, "it plays to the end in real time: \(String(format: "%.3f", reached)) s in \(String(format: "%.1f", Date().timeIntervalSince(t0))) s (status \(player.timeControlStatus.rawValue) \(player.reasonForWaitingToPlay?.rawValue ?? ""))")
say(gaps < 0.5, "the clock never stood still for more than half a second: longest \(String(format: "%.2f", gaps)) s")
let errs = item.errorLog()?.events ?? []
say(errs.isEmpty, "no error logged: \(errs.map { "\($0.errorStatusCode) \($0.errorComment ?? "")" })")
let stalls = item.accessLog()?.events.map { $0.numberOfStalls }.reduce(0, +) ?? 0
say(stalls == 0, "no stall: \(stalls)")
player.rate = 0

for f in frames {
  // the middle of the frame: the picture shown over [f/fps, (f+1)/fps)
  let t = CMTime(value: CMTimeValue(f * 1000 + 500), timescale: CMTimeScale(fps * 1000))
  var done = false
  player.seek(to: t, toleranceBefore: .zero, toleranceAfter: .zero) { _ in done = true }
  _ = wait(10) { done }
  var buf: CVPixelBuffer?
  _ = wait(5) {
    if out.hasNewPixelBuffer(forItemTime: t) { buf = out.copyPixelBuffer(forItemTime: t, itemTimeForDisplay: nil) }
    return buf != nil
  }
  guard let pb = buf else { print("frame \(f): none"); continue }
  CVPixelBufferLockBaseAddress(pb, .readOnly)
  let w = CVPixelBufferGetWidth(pb), h = CVPixelBufferGetHeight(pb), row = CVPixelBufferGetBytesPerRow(pb)
  let p = CVPixelBufferGetBaseAddress(pb)!.assumingMemoryBound(to: UInt8.self)
  var s = [0.0, 0.0, 0.0]
  var n = 0.0
  for gy in 0..<16 { for gx in 0..<16 {
    let x = (gx * w) / 16 + w / 32, y = (gy * h) / 16 + h / 32
    let o = y * row + x * 4
    s[0] += Double(p[o + 2]); s[1] += Double(p[o + 1]); s[2] += Double(p[o]); n += 1
  } }
  CVPixelBufferUnlockBaseAddress(pb, .readOnly)
  print("frame \(f): \(Int(s[0] / n)) \(Int(s[1] / n)) \(Int(s[2] / n))")
}

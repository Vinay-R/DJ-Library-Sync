import AppKit
let dir = URL(fileURLWithPath:CommandLine.arguments[1])
for size in [16,32,128,256,512] {
  for scale in [1,2] {
    let pixels = size * scale
    let rep = NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:pixels,pixelsHigh:pixels,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep:rep)
    let transform=NSAffineTransform()
    transform.scale(by:CGFloat(pixels)/1024)
    transform.concat()
    let rect=NSRect(x:82,y:82,width:860,height:860)
    let shape=NSBezierPath(roundedRect:rect,xRadius:186,yRadius:186)
    let gradient=NSGradient(starting:NSColor(srgbRed:0,green:0.8,blue:1,alpha:1),
                            ending:NSColor(srgbRed:0.98,green:0.12,blue:0.55,alpha:1))!
    gradient.draw(in:shape,angle:330)
    NSColor.white.setFill()
    for (index,h) in [144,370,602,285,162].enumerated() {
        let r=NSRect(x:202+index*137,y:512-h/2,width:72,height:h)
        NSBezierPath(roundedRect:r,xRadius:36,yRadius:36).fill()
    }
    let name="icon_\(size)x\(size)"+(scale==2 ? "@2x":"")+".png"
    try rep.representation(using:.png,properties:[:])!.write(to:dir.appendingPathComponent(name))
  }
}

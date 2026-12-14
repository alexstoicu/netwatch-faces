// netwatch-faces uploader: sends a watch face (.iwf.lz) to an ID208 Plus (IDW13) over Bluetooth LE, from Windows.
// Usage: upload_face.exe <watch Bluetooth address, e.g. AA:BB:CC:DD:EE:FF> <face.iwf.lz> <unpacked size in bytes>
// Protocol (vendor service 0x0AF0, write 0x0AF6, notify 0x0AF7):
//   02 f0 ; d1 08 ff <u32 unpacked size> 02 <name> 00 (prepare) ; d1 01 ff <u32 file size> 02 <name> 00 (start) ;
//   d1 05 0a ; d1 02 00 <=177 bytes> (data, watch acks every 10 chunks) ; d1 03 <u32 byte sum> (end).
// Turn the phone's Bluetooth off first. A face name already on the watch is refused. Set PROBE=1 to only ask for space.
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Storage.Streams;

static class Ext {
    public static T W<T>(this Windows.Foundation.IAsyncOperation<T> op){
        var sw=System.Diagnostics.Stopwatch.StartNew();
        while(op.Status==Windows.Foundation.AsyncStatus.Started){ if(sw.ElapsedMilliseconds>20000){op.Cancel();throw new TimeoutException();} Thread.Sleep(10);}
        if(op.Status==Windows.Foundation.AsyncStatus.Error) throw op.ErrorCode;
        return op.GetResults();
    }
}
class UploadFace {
    static int crc16(byte[] d){ int c=0xFFFF; foreach(byte bb in d){ c^=(bb<<8); for(int i=0;i<8;i++){ c=((c&0x8000)!=0)?((c<<1)^0x1021):(c<<1); c&=0xFFFF; } } return c; }
    static GattCharacteristic Find(GattDeviceService s, ushort u){
        var r=s.GetCharacteristicsAsync(BluetoothCacheMode.Uncached).W();
        return r.Characteristics.FirstOrDefault(c=>c.Uuid==BluetoothUuidHelper.FromShortId(u));
    }
    static volatile int lastAckBytes=0;
    static GattCharacteristic g_wr;
    static void Write(byte[] p, bool resp){
        var w=new DataWriter(); w.WriteBytes(p);
        g_wr.WriteValueAsync(w.DetachBuffer(), resp?GattWriteOption.WriteWithResponse:GattWriteOption.WriteWithoutResponse).W();
    }
    static volatile byte[] lastRx=null;
    static byte[] WaitRx(byte a,byte b,int ms){ var sw=System.Diagnostics.Stopwatch.StartNew(); while(sw.ElapsedMilliseconds<ms){ var r=lastRx; if(r!=null&&r.Length>=2&&r[0]==a&&r[1]==b){lastRx=null;return r;} Thread.Sleep(5);} return null; }
    static byte[] Hdr(byte op,uint v,string name){ var l=new System.Collections.Generic.List<byte>{0xD1,op,0xFF}; l.AddRange(BitConverter.GetBytes(v)); l.Add(0x02); l.AddRange(Encoding.ASCII.GetBytes(name)); l.Add(0); return l.ToArray(); }
    static void Main(string[] args){
        if(args.Length<2){ Console.WriteLine("usage: upload_face.exe <MAC> <file.iwf.lz> [prepare_size]"); return; }
        ulong addr=Convert.ToUInt64(args[0].Replace(":",""),16);
        byte[] file=File.ReadAllBytes(args[1]);
        string name=Path.GetFileName(args[1]);
        uint prep=args.Length>2?uint.Parse(args[2]):(uint)file.Length;
        Console.WriteLine("Connecting "+args[0]+" ... file "+name+" "+file.Length+" bytes");
        BluetoothLEDevice dev=null;
        for(int t=0;t<5&&dev==null;t++){ dev=BluetoothLEDevice.FromBluetoothAddressAsync(addr).W(); if(dev==null){Console.WriteLine("  watch not visible, retrying..."); Thread.Sleep(2000);} }
        if(dev==null){ Console.WriteLine("FAIL: watch not found (wake it / phone BT off)"); return; }
        var svc=dev.GetGattServicesForUuidAsync(BluetoothUuidHelper.FromShortId(0x0AF0),BluetoothCacheMode.Uncached).W().Services.First();
        g_wr=Find(svc,0x0AF6); var no=Find(svc,0x0AF7);
        no.ValueChanged += (s,e)=>{ var b=new byte[e.CharacteristicValue.Length]; DataReader.FromBuffer(e.CharacteristicValue).ReadBytes(b);
            if(b.Length>=11 && b[0]==0xD1 && b[1]==0x02){ lastAckBytes=b[7]|(b[8]<<8)|(b[9]<<16)|(b[10]<<24); }
            else { lastRx=b; Console.WriteLine("  RX "+BitConverter.ToString(b)); } };
        no.WriteClientCharacteristicConfigurationDescriptorAsync(GattClientCharacteristicConfigurationDescriptorValue.Notify).W();
        Thread.Sleep(300);
        Write(new byte[]{0x02,0xF0}, true); WaitRx(0x02,0xF0,3000);
        Write(Hdr(0x08,prep,name), false); var r=WaitRx(0xD1,0x08,5000);
        if(r==null||r.Length<3||r[2]!=0){ Console.WriteLine("FAIL: prepare (d1 08) rejected"); dev.Dispose(); return; }
        if(Environment.GetEnvironmentVariable("PROBE")=="1"){ Console.WriteLine("PROBE OK"); dev.Dispose(); return; }
        Write(Hdr(0x01,(uint)file.Length,name), false); r=WaitRx(0xD1,0x01,5000);
        if(r==null||r.Length<3||r[2]!=0){ Console.WriteLine("FAIL: start (d1 01) rejected"); dev.Dispose(); return; }
        Write(new byte[]{0xD1,0x05,0x0A}, false); WaitRx(0xD1,0x05,3000);
        int off=0, chunks=0;
        while(off<file.Length){
            int n=Math.Min(177, file.Length-off);
            var chunk=new byte[3+n]; chunk[0]=0xD1; chunk[1]=0x02; chunk[2]=0x00;
            Array.Copy(file,off,chunk,3,n); Write(chunk,false);
            off+=n; chunks++;
            if(chunks%10==0){ var sw=System.Diagnostics.Stopwatch.StartNew(); while(lastAckBytes<off && sw.ElapsedMilliseconds<5000) Thread.Sleep(2);
                if(lastAckBytes<off){ Console.WriteLine("FAIL: no ack at "+off); dev.Dispose(); return; } }
            if(chunks%100==0) Console.WriteLine("  sent "+off+"/"+file.Length);
        }
        Thread.Sleep(300);
        uint sum=0; foreach(byte bb in file) sum+=bb;
        var end=new byte[6]; end[0]=0xD1; end[1]=0x03; BitConverter.GetBytes(sum).CopyTo(end,2);
        Write(end,false); r=WaitRx(0xD1,0x03,8000);
        Console.WriteLine(r!=null&&r.Length>=3&&r[2]==0 ? "OK: watch accepted the face" : "FAIL: end not acknowledged");
        dev.Dispose();
    }
}

using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Speech.AudioFormat;
using System.Speech.Recognition;

static class SpeechBridge {
    static int Main(string[] args) {
        if(args.Length!=1 || (args[0]!="zh-CN" && args[0]!="en-US"))return 2;
        try {
            var info=SpeechRecognitionEngine.InstalledRecognizers().FirstOrDefault(
                r=>r.Culture.Name.Equals(args[0],StringComparison.OrdinalIgnoreCase));
            if(info==null)return 3;
            using(var input=Console.OpenStandardInput())
            using(var audio=new MemoryStream()) {
                var buffer=new byte[8192]; int count;
                while((count=input.Read(buffer,0,buffer.Length))>0) {
                    if(audio.Length+count>640000)return 4;
                    audio.Write(buffer,0,count);
                }
                if(audio.Length<3200 || audio.Length%2!=0)return 4;
                audio.Position=0;
                using(var engine=new SpeechRecognitionEngine(info)){
                    engine.LoadGrammar(new DictationGrammar());
                    var format=new SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono);
                    engine.SetInputToAudioStream(audio,format);
                    var words=new StringBuilder();
                    using(var finished=new System.Threading.ManualResetEvent(false)) {
                        Exception problem=null;
                        engine.SpeechRecognized+=(sender,e)=>{
                            if(words.Length>0)words.Append(args[0]=="zh-CN"?"，":" ");
                            words.Append(e.Result.Text);
                        };
                        engine.RecognizeCompleted+=(sender,e)=>{problem=e.Error;finished.Set();};
                        engine.InitialSilenceTimeout=TimeSpan.FromSeconds(20);
                        engine.RecognizeAsync(RecognizeMode.Multiple);
                        if(!finished.WaitOne(24000) || problem!=null)return 6;
                    }
                    byte[] utf=new UTF8Encoding(false).GetBytes(words.ToString());
                    using(var output=Console.OpenStandardOutput())output.Write(utf,0,utf.Length);
                }
            }
            return 0;
        } catch(Exception error) {Console.Error.WriteLine(error.GetType().Name+" "+error.Message);return 5;}
    }
}

using System.Reflection;
using System.Runtime.InteropServices;

namespace NovelAiImageSdk;

internal static class Native
{
    private const string Library = "novelai_image_sdk_c";

    static Native()
    {
        NativeLibrary.SetDllImportResolver(typeof(Native).Assembly, Resolve);
    }

    private static IntPtr Resolve(string name, Assembly assembly, DllImportSearchPath? path)
    {
        if (name != Library)
        {
            return IntPtr.Zero;
        }
        // An explicit path wins, which is how tests and source builds point at
        // a freshly compiled library instead of the packaged one.
        var explicitPath = Environment.GetEnvironmentVariable("NOVELAI_SDK_LIBRARY");
        if (!string.IsNullOrEmpty(explicitPath) && NativeLibrary.TryLoad(explicitPath, out var handle))
        {
            return handle;
        }
        return NativeLibrary.TryLoad(name, assembly, path, out handle) ? handle : IntPtr.Zero;
    }

    [StructLayout(LayoutKind.Sequential)]
    internal struct Buffer
    {
        public IntPtr Data;
        public UIntPtr Length;
        public UIntPtr Capacity;
    }

    [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
    internal static extern IntPtr nai_client_new(
        [MarshalAs(UnmanagedType.LPUTF8Str)] string payload,
        ref Buffer error);

    [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
    internal static extern int nai_call(
        IntPtr client,
        [MarshalAs(UnmanagedType.LPUTF8Str)] string method,
        [MarshalAs(UnmanagedType.LPUTF8Str)] string? payload,
        ref Buffer output);

    [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
    internal static extern void nai_buffer_free(ref Buffer buffer);

    [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
    internal static extern void nai_client_free(IntPtr client);
}

import io
import datetime
import numpy as np
import pydicom
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid

def create_synthetic_dicom_bytes(patient_id: str = "PT_CLINICAL_9082", modality: str = "CT") -> bytes:
    """
    Generates a synthetically valid DICOM (.dcm) binary byte stream 
    with standard medical headers and anatomical pixel matrix for instant PACS testing.
    """
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

    ds = FileDataset("sample.dcm", {}, file_meta=file_meta, preamble=b"\0" * 128)
    ds.is_little_endian = True
    ds.is_implicit_VR = False

    # Patient & Study Information
    ds.PatientName = "DOE^JANE"
    ds.PatientID = patient_id
    ds.PatientBirthDate = "19720412"
    ds.PatientSex = "F"
    ds.PatientAge = "053Y"
    ds.StudyDate = datetime.datetime.now().strftime("%Y%m%d")
    ds.StudyTime = datetime.datetime.now().strftime("%H%M%S")
    ds.Modality = modality
    ds.StudyDescription = f"Routine Clinical {modality} Protocol"

    # Image Geometry & Spatial Metadata
    ds.Rows = 256
    ds.Columns = 256
    ds.PixelSpacing = [0.85, 0.85]
    ds.SliceThickness = 1.25
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 12
    ds.HighBit = 11
    ds.PixelRepresentation = 0
    ds.RescaleIntercept = -1024.0
    ds.RescaleSlope = 1.0

    # Generate Synthetic Anatomical Density Matrix (HU windowing simulation)
    x = np.linspace(-3, 3, 256)
    y = np.linspace(-3, 3, 256)
    xx, yy = np.meshgrid(x, y)
    r = np.sqrt(xx**2 + yy**2)
    
    # Tissue attenuation profile: background, soft tissue, hyperdense lesion center
    tissue_mask = np.where(r < 2.2, 1000, 0)
    lesion_mask = np.where(np.sqrt((xx-0.5)**2 + (yy-0.4)**2) < 0.6, 1200, 0)
    synthetic_hu = (tissue_mask + lesion_mask + np.random.normal(0, 50, (256, 256))).clip(0, 4095)

    ds.PixelData = synthetic_hu.astype(np.uint16).tobytes()

    buffer = io.BytesIO()
    ds.save_as(buffer)
    buffer.seek(0)
    return buffer.getvalue()

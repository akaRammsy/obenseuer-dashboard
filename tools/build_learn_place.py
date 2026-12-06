"""place() of build_learn.py: scene name -> short place label. Kept in sync by hand."""
import re
SCENE = {'Open Sewer Tenement': 'Residential market square', 'Interior Tenement A': 'Tenement A', 'Interior Tenement B': 'Tenement B (Passmore)',
         'Interior Tenement Deekula C': 'Deekula C', 'Interior Tenement General Store': 'One Stop Shop', 'Interior Tenement Speakeasy': 'Speakeasy, Tenement A basement',
         'Interior Tenement Gatehouse': 'Gatehouse jail', 'Interior Mines Shroom Farm Apartment': 'Mines shroom farm', 'Interior Mines Canteen': 'Mines canteen',
         'Interior Mines Office': 'Mines office', 'Interior Mines Potato Mine': 'Potato Mine (Mines)', 'Open Sewer Mines': 'Mines', 'Open Sewer Bazaar': 'Bazaar streets'}
def place(scene):
    s = SCENE.get(scene) or re.sub(r'^Interior Bazaar ', 'Bazaar: ', re.sub(r'^Interior Tenement ', '', re.sub(r'^Interior Mines ', 'Mines: ', scene)))
    return s
